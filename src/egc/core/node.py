# import asyncio
import time
from dataclasses import replace
from pathlib import Path
from typing import List, Optional, Any
from pycardano import *

from electionguard import serialize

from .ogmios     import *
from .publisher  import *
from .subscriber import *
from .election   import *
from .plutus     import *
from .ipfs       import *
from .phase      import *

from .utils import make_log_call
import logging

LOG = logging.getLogger(__name__)
LOG_CALL = make_log_call(log_fn=LOG.debug)


# This should be a long timeout because it will often depend on other people
# setting up or fixing things on their PCs, or making decisions like what to
# vote on.
# TODO how long though?
AWAIT_TIMEOUT_SEC = 3600


# TODO should this operate on ElectionEvents? channel seems better so far
# TODO handle state changes on rollbacks
def make_event_handler(ipfs: IPFSService, store: RecordStore, own_ch_id: Optional[ChannelId]):
    LOG_CALL()

    def on_channel_event(event: ChannelEvent):
        LOG.info('on_channel_event')
        LOG.info('\n' + pformat(event) + '\n')

        if getattr(event, 'output_state', None) is None:
            return

        # Maintains a map of channel id -> (peerid, maddrs) for use as
        # bootstrapping peers.
        try:
            opt_ipfs_node = event.output_state.state.ipfs_node
            ipfs.set_channel_node(event.channel_id, opt_ipfs_node)
        except Exception as e:
            LOG.error(e)

        # Queues new records to be fetched, with retry logic.
        try:
            ch_str = channel_id_to_string(event.channel_id)
            new_records = event.output_state.state.new_records
            for r in new_records:
                LOG.info(f'{ch_str} posted {r.metadata}')
                store.record_seen_on_chain(r)
                ipfs.fetch_record_soon(r)
        except Exception as e:
            LOG.error(e)

    return on_channel_event


class ElectionNode:

    def __init__(
        self,

        # Where to keep records_posting, records_verified, and other files as needed.
        private_dir: Path,

        # For deriving the ChannelId and naming state dirs.
        # Observers still get these to simplify tests, but they never go on chain.
        role: str,
        role_index: int,

        # May both be None in case of an observer.
        # All other roles should set them both from the beginning.
        # script: Optional[ElectionScript] = None,
        election_cfg: Optional[ElectionConfig] = None,

        # No need for keys_dir or key_name if you pass an existing wallet.
        # You can also omit them without passing wallet, in which case a new
        # Wallet will generated based on the role + index and saved in the
        # default dir. This logic is handled by the Publisher.
        wallet: Optional[Wallet] = None,
        keys_dir: Optional[Path] = None,
        key_name: Optional[Path] = None,

    ):
        LOG.debug('ElectionNode.__init__')

        self.private_dir = Path(private_dir)
        self.records_posting_dir  = self.private_dir / 'records' / 'posting'
        self.records_rejected_dir = self.private_dir / 'records' / 'rejected'
        self.records_verified_dir = self.private_dir / 'records' / 'verified'

        # May be None in case of an Observer.
        # self.script: Optional[Script] = script
        self.election_cfg: Optional[ElectionConfig] = election_cfg

        # Always exists, but may not be used for anything in case of an Observer.
        self.publisher = ElectionPublisher(
            role       = role,
            role_index = role_index,
            wallet     = wallet,
            keys_dir   = keys_dir,
            key_name   = key_name,
        )

        self.store = RecordStore(
            records_posting_dir  = self.records_posting_dir,
            records_rejected_dir = self.records_rejected_dir,
            records_verified_dir = self.records_verified_dir,
        )

        self.verifier = Verifier(store = self.store, verifier_id = self.channel_str())
        # TODO self.verifier.start() style?

        self.ipfs = IPFSService(store = self.store, verifier = self.verifier)
        self.ipfs.start()

        # if self.script is None:
        #     LOG.debug('ElectionNode skipping subscriber init because script is None')
        #     self.subscriber = None

        # else:
        if self.election_cfg is None:
            LOG.debug('ElectionNode skipping subscriber init because config is None')
            self.subscriber = None
            self.election = None # TODO rename election_ctx to avoid confusion?
        else:
            self.subscribe(self.election_cfg)

        LOG.info(f'Started {self.channel_str()} node.')

    def subscribe(
            self,
            election_cfg: ElectionConfig,
            on_event=lambda x: None,
            on_error=lambda x: None,
            on_channel_event=lambda x: None,
        ):
        self.election_cfg = election_cfg
        self.election = ElectionContext.from_config(election_cfg)

        handler = make_event_handler(
            # self.records_verified_dir,
            # self.records_posting_dir,
            self.ipfs,
            self.store,
            self.channel_id(),
        )

        self.subscriber = ElectionSubscriber(
            election = self.election,
            record_store = self.store,
            verifier = self.verifier,
            on_event = on_event,
            on_error = on_error,
            on_channel_event = handler,
        )
        self.subscriber.start()

    # def _guard_script(self):
    #     if self.script is None:
    #         raise Exception('Add a script first')

    def channel_id(self) -> Optional[ChannelId]:
        return self.publisher.channel_id()

    def channel_str(self) -> str:
        return self.publisher.channel_str()

    def current_utxo(self, channel_id=None) -> Optional[UTxO]:
        if channel_id is None:
            channel_id = self.channel_id()
        return self.subscriber.current_utxo(channel_id)

    def current_state(self, channel_id=None) -> Optional[ChannelState]:
        if channel_id is None:
            channel_id = self.channel_id()
        return self.subscriber.current_state(channel_id)

    def current_phase(self) -> EgcPhase:
        if self.subscriber is None:
            return EgcPhase.NOT_INDEXED
        return self.subscriber.current_phase()

    def all_channel_publishers(self):
        "Used to prevent duplicate requests."
        pubs = {}
        for channel_id in self.subscriber.all_channel_ids():
            vkh = self.subscriber.channel_vkh(channel_id)
            pubs[vkh] = channel_id
        return pubs

    def await_tx_confirmed(
            self,
            tx: Transaction,
            subscriber_too: bool = True # set False when there's no subscriber
        ):
        # TODO how to handle cases not indexed by STT cleanly? (collateral etc)

        if tx is None:
            LOG.warning('await_tx_confirmed called with None. Waiting 1 block instead.')
            await_blocks(1)
            return

        assert isinstance(tx, Transaction), f'wrong tx type: {type(tx)}'

        ch_str = self.channel_str()
        tx_str = str(tx.id)

        try:
            self.publisher.await_tx_confirmed(tx)
            LOG.debug(f'{ch_str} publisher confirmed tx {tx.id}')

            if subscriber_too:
                self.subscriber.await_tx_confirmed(tx_str)
                LOG.debug(f'{ch_str} subscriber confirmed tx {tx.id}')
        except Exception as e:
            LOG.error(e)
            # TODO does this help prevent any further errors in cleanup etc?
            LOG.warning('Error during await_tx_confirmed. Waiting 1 block before raising.')
            await_blocks(1)
            raise

    def await_phase(self, phase: EgcPhase, timeout=AWAIT_TIMEOUT_SEC):
        # long timeout because this is often waiting for multiple admin txs
        self.subscriber.await_phase(phase, timeout=timeout)

    def await_channel(self, role: str, timeout=AWAIT_TIMEOUT_SEC):
        # long timeout because this is often waiting for multiple admin txs
        vkh = self.publisher.wallet.vkh
        return self.subscriber.await_channel(vkh, role, timeout)

    def await_collateral(self, timeout=AWAIT_TIMEOUT_SEC):
        utxo = self.publisher.await_collateral()
        assert utxo is not None
        return

    def await_records(self, records=[], timeout=AWAIT_TIMEOUT_SEC):
        # TODO how should this relate to loading verified records from the store?
        deadline = time.monotonic() + timeout
        while True:
            n = self.store.count_unverified_records(records)
            if n == 0:
                return
            if time.monotonic() > deadline:
                raise TimeoutError(f'Failed to fetch and verify {n} records within {timeout}s.')
            time.sleep(1)

    def balance_and_sign_state_transition_tx(
            self,
            txb: TransactionBuilder,
            cont_utxo: UTxO,
        ) -> Transaction:

        """Balance a transaction where rather than using a change address as
        PyCardano assumes, we want the deduct it from the value of cont_utxo
        (the STT continuation). This requires some specific setup of the
        builder and cont_utxo. See post_public_records below
        for an example."""

        # 1. Have Ogmios compute real ex_units, write them onto the redeemers.
        ogmios_retry(
            lambda: evaluate_and_set_ex_units(txb, cont_utxo)
        )

        # 2. Now that ex_units are pinned, converge fee + output coin.
        set_out_value_and_fee(txb, cont_utxo)

        # 3. Final body (bakes script_data_hash from the now-final redeemer).
        tx_body = txb._build_tx_body()

        # Sanity check: inputs balance outputs.
        total_in = sum(u.output.amount.coin for u in txb.inputs)
        total_out = sum(o.amount.coin for o in tx_body.outputs)
        assert total_in == total_out + tx_body.fee, (
            f"Unbalanced: in={total_in}, out={total_out}, fee={tx_body.fee}"
        )

        # Witness set + sign body hash.
        witness_set = txb.build_witness_set()
        if witness_set.vkey_witnesses is None:
            witness_set.vkey_witnesses = []

        signature = self.publisher.wallet.sk.sign(tx_body.hash())
        witness_set.vkey_witnesses.append(
            VerificationKeyWitness(self.publisher.wallet.vk, signature)
        )

        tx_signed = Transaction(
            transaction_body        = tx_body,
            transaction_witness_set = witness_set,
            auxiliary_data          = txb.auxiliary_data,
        )

        return tx_signed


    ### batching ###

    def batch_list(self) -> list[tuple[RecordMetadataRelPath, r.PublicRecord]]:
        LOG_CALL()
        return self.store.list_records_posting()

    def batch_add(self, metadata: r.PublicRecordMetadata, obj: Any) -> Path:
        LOG_CALL()
        return self.store.save_record_posting(metadata, obj)

    def batch_drop(self, relpath: RecordMetadataRelPath):
        LOG_CALL()
        return self.store.drop_record_posting(relpath)

    def _batch_assemble(
            self,
            indexes: list[int],
            min_size: int,
            max_size: int
        ) -> tuple[
                list[tuple[dict, PublicRecordMetadata]], # current batch
                int # n records remaining to post after current batch
            ]:
        """This is where the min privacy and max TX size logic will go.
        For now it just needs to load json dicts (untyped) and pair them with
        their metadata.
        """
        LOG.info(f'_batch_assemble locals: {locals()}')
        # paths = [p for (p, m) in self.batch_list()]
        pm_pairs = self.batch_list()
        LOG.info(f'pm_pairs: {pm_pairs}')
        if indexes:
            pm_pairs = [pm_pairs[i] for i in indexes]
            LOG.info(f'pm_pairs matching indexes: {pm_pairs}')
        n_total = len(pm_pairs)
        LOG.debug(f'n_total: {n_total}')
        if n_total < min_size:
            raise Exception(f'Failed to assemble batch. Have {n_total} records but min_size is {min_size}.')
        pm_pairs = pm_pairs[:max_size] # TODO off by one?
        n_to_post = len(pm_pairs)
        LOG.debug(f'n_to_post: {n_to_post}')
        assert n_to_post <= max_size
        LOG.info(f'pm_pairs after size cutoff: {pm_pairs}')
        dm_pairs = []
        for (relpath, meta) in pm_pairs:
            LOG.info(f'relpath: {relpath}')
            LOG.info(f'meta: {meta}')
            # with relpath.open('r') as f:
            #     data = json.load(f) # TODO util fn?
            data = self.store.load_record_posting_json(relpath)
            dm_pair = (data, meta)
            LOG.info(f'dm_pair: {dm_pair}')
            dm_pairs.append(dm_pair)

        n_remaining = n_total - n_to_post
        LOG.debug(f'n_remaining: {n_remaining}')

        return (dm_pairs, n_remaining)


    def batch_post(
            self,
            indexes: list[int] = [],
            min_size: int = 1,
            max_size: int = 10,
            all_: bool = False,
            # new_phase: Optional[Phase] = None,
            new_egc_phase: EgcPhase = None, # only available to admin
        ):
        """Post a batch of the public records saved in the posting dir. Will
        be useful later for more detailed batching policies to preserve voter
        privacy or improve speed (depending what the voters prefer).
        """

        LOG_CALL()

        assert len(indexes) == 0 or not all_, 'Picking indexes incompatible with posting --all records.'

        # TODO how should this actually be handled?
        if len(self.batch_list()) == 0:
            return None

        (pairs, n_remaining) = self._batch_assemble(indexes, min_size, max_size)
        LOG.debug(f'pairs: {pairs}')
        LOG.debug(f'n_remaining: {n_remaining}')

        is_last_tx = not all_ or n_remaining < 1
        LOG.debug(f'is_last_tx: {is_last_tx}')

        LOG.debug(f'new_egc_phase: {new_egc_phase}')
        if new_egc_phase is not None and is_last_tx:
            old_egc_phase = self.current_phase()
            LOG.debug(f'old_egc_phase: {old_egc_phase}')
            old_onchain_phase = resolve_onchain_phase(old_egc_phase)
            LOG.debug(f'old_onchain_phase: {old_onchain_phase}')
            new_onchain_phase = resolve_onchain_phase(new_egc_phase)
            assert new_onchain_phase is not None
            guard_phase_transition(old_onchain_phase, new_onchain_phase)
        else:
            new_onchain_phase = None
        LOG.debug(f'new_onchain_phase: {new_onchain_phase}')

        LOG.debug('posting records')
        tx = self.post_public_records(
            new_record_pairs = pairs,
            new_phase = new_onchain_phase,
        )

        if is_last_tx:
            LOG.debug('returning final tx, which should be awaited by caller')
            return tx

        else:
            LOG.debug('waiting for batch post tx to confirm')
            self.await_tx_confirmed(tx, subscriber_too=False) # TODO true?
            LOG.debug('posting the next batch of --all records')
            return self.batch_post(
                indexes       = [], # TODO can this ever be non empty?
                min_size      = min_size,
                max_size      = max_size,
                all_          = all_,
                new_egc_phase = new_egc_phase,
            )


    def consolidate_if_needed(self, max_utxos=100):
        "Automatically consolidate UTXOs when there are getting to be a lot."
        # TODO is this helpful for eliminating "random" tx failures?
        # TODO how many should count as too many?
        utxos = get_utxos_for_addr(self.publisher.wallet.addr)
        LOG.debug('UTxOs at publisher address: %s' % len(utxos))
        if len(utxos) > max_utxos:
            LOG.warning(f'Auto-consolidating UTXOs because there are more than {max_utxos}.')
            self.publisher.consolidate_utxos()
            LOG.warning('Waiting one more block at the node level too.')
            await_blocks(1) # TODO remove?


    ### contract operations ###

    # TODO factor out the common parts of set_ipfs_node and post_public_records

    # TODO is the name not clear enough about this posting on chain?
    def set_ipfs_node(
            self,
            explicit_hints: list[str],
            n_global_hints: int,
            n_local_hints: int,
        ):

        LOG.debug('ElectionNode.set_ipfs_node')

        # TODO is there a better place to put this?
        # self.consolidate_if_needed()

        ch_str = self.channel_str()

        tx_msgs = []

        pub_col_utxo = self.publisher.await_collateral()
        LOG.debug('pub_col_utxo: %s' % pformat(pub_col_utxo))

        in_utxo  = self.current_utxo()
        in_datum = self.current_state()

        # in_datum should be one of the ChannelState wrapper types:
        # AdminChannel or SubChannel. Whichever type it is will be re-used
        # throughout.
        LOG.debug('in_datum: %s' % pformat(in_datum))
        assert isinstance(in_datum, ChannelState)

        # Same goes with the inner state type: re-use to match original type.
        in_state = in_datum.state
        LOG.debug('in_state: %s' % pformat(in_state))

        # TODO this is the first unique part
        opt_new_node = self.ipfs.get_own_node(
            explicit_hints = explicit_hints,
            n_global_hints = n_global_hints,
            n_local_hints  = n_local_hints,
        )
        # LOG.info(f'first hint type: {type(opt_own_node.value.hints[0])}')
        out_state = replace(
            in_state,
            ipfs_node = opt_new_node,
            new_records = [],
            seq = in_state.seq + 1,
        )

        LOG.debug('out_state: %s' % pformat(out_state))

        tx_msgs.append(f'{ch_str} set ipfs node to {opt_new_node}')

        # Re-wrap in original ChannelState type.
        out_datum = replace(in_datum, state=out_state)
        assert isinstance(out_datum, ChannelState)
        LOG.debug('out_datum: %s' % pformat(out_datum))

        # The continuation UTXO will have its ADA value auto-adjusted to make the
        # TX balance, but needs the other assets to be correct already. So we
        # start with a copy of the in_utxo Value with the STT. The original
        # is left alone (not mutated) so we don't mess up PyCardano calculations.
        cont_value = Value.from_primitive(in_utxo.output.amount.to_primitive()) # deep copy
        cont_addr = Address(self.election.script.policy_id, network=Network.TESTNET) # TODO dynamic network
        cont_utxo = TransactionOutput(
            address = cont_addr,
            amount  = cont_value,
            datum   = out_datum,
        )

        # The continuation redeemer will have its ex_units set to make the TX
        # balance, so it's important not to set them here.
        # TODO and this is the second unique part
        cont_redeemer = Redeemer(data=SetIpfsNode())

        # TX building is pretty standard other than the cont_* parts above.
        txb = (
            TransactionBuilder(OGMIOS_CTX)
            .add_script_input(
                in_utxo,
                script=self.election.script.spend_script,
                redeemer=cont_redeemer
            )
            .add_output(cont_utxo)
        )
        txb.collaterals.append(pub_col_utxo)
        txb.required_signers = [self.publisher.wallet.vkh]

        # Fancy stuff here.
        tx_signed = self.balance_and_sign_state_transition_tx(
            txb,
            cont_utxo,
        )

        self.publisher.submit_tx(tx_signed)

        for msg in tx_msgs:
            LOG.info(msg)

        return tx_signed


    def post_public_records(
            self,
            new_record_pairs: list[tuple[dict, PublicRecordMetadata]],
            new_phase: Optional[ElectionPhase] = None,
        ) -> Transaction:
        """Post a list of public records immediately. Note that this is
        separate from post_batch, which loads existing records from the posting
        dir.
        """

        LOG_CALL()

        # TODO is there a better place to put this?
        # self.consolidate_if_needed()

        assert len(new_record_pairs) > 0, 'post_public_records new_record_pairs empty'

        ch_str = self.channel_str()

        new_records: list[PublicRecord] = self.ipfs.publish_and_make_records(new_record_pairs)
        LOG.debug('new_records: %s' % pformat(new_records))

        tx_msgs = []

        pub_col_utxo = self.publisher.await_collateral()
        LOG.debug('pub_col_utxo: %s' % pformat(pub_col_utxo))

        # (in_utxo, in_datum) = self.state()
        in_utxo  = self.current_utxo()
        in_datum = self.current_state()

        # in_datum should be one of the ChannelState wrapper types:
        # AdminChannel or SubChannel. Whichever type it is will be re-used
        # throughout.
        assert isinstance(in_datum, ChannelState)
        LOG.debug('in_datum: %s' % pformat(in_datum))

        # Same goes with the inner state type: re-use to match original type.
        in_state = in_datum.state
        # assert isinstance(in_state, AdminChannelState)
        LOG.debug('in_state: %s' % pformat(in_state))

        out_state = replace(
            in_state,
            new_records = new_records,
            seq = in_state.seq + 1,
        )

        if isinstance(out_state, AdminChannelState):
            out_state = replace(
                out_state,
                phase = in_state.phase if new_phase is None else new_phase,
            )
        else:
            assert new_phase is None, f'{ch_str} tried to advance phase, but is not an admin'

        # assert isinstance(out_state, AdminChannelState)
        LOG.debug('out_state: %s' % pformat(out_state))

        for record in new_records:
            tx_msgs.append(f'{ch_str} posted {record}')

        # Re-wrap in original ChannelState type.
        out_datum = replace(in_datum, state=out_state)
        assert isinstance(out_datum, ChannelState)
        LOG.debug('out_datum: %s' % pformat(out_datum))

        # The continuation UTXO will have its ADA value auto-adjusted to make the
        # TX balance, but needs the other assets to be correct already. So we
        # start with a copy of the in_utxo Value with the STT. The original
        # is left alone (not mutated) so we don't mess up PyCardano calculations.
        cont_value = Value.from_primitive(in_utxo.output.amount.to_primitive()) # deep copy
        cont_addr = Address(self.election.script.policy_id, network=Network.TESTNET) # TODO dynamic network
        cont_utxo = TransactionOutput(
            address = cont_addr,
            amount  = cont_value,
            datum   = out_datum,
        )

        # The continuation redeemer will have its ex_units set to make the TX
        # balance, so it's important not to set them here.
        cont_redeemer = Redeemer(data=PostPublicRecords())

        # TX building is pretty standard other than the cont_* parts above.
        txb = (
            TransactionBuilder(OGMIOS_CTX)
            .add_script_input(
                in_utxo,
                script=self.election.script.spend_script,
                redeemer=cont_redeemer
            )
            .add_output(cont_utxo)
        )
        txb.collaterals.append(pub_col_utxo)
        txb.required_signers = [self.publisher.wallet.vkh]

        # Fancy stuff here.
        tx_signed = self.balance_and_sign_state_transition_tx(
            txb,
            cont_utxo,
        )

        self.publisher.submit_tx(tx_signed)

        if new_phase is not None:
            tx_msgs.append(f'{ch_str} advanced phase to {new_phase}')

        for msg in tx_msgs:
            LOG.info(msg)

        # TODO should this happen earlier, before making the tx?
        self.store.records_posted(new_records)

        return tx_signed

    def return_collateral(self, return_addr: Optional[str] = None):
        # TODO only auto return if collateral originally came from admin/funder
        if self.election is None:
            LOG.info('No election, so no need to return collateral.')
            return
        # TODO return collateral to the channel rather than a person?
        # return_addr = self.subscriber.admin_address()
        if return_addr is None:
            return_addr = self.election.deployment.funder_address
        return_addr = Address.from_primitive(return_addr)
        return self.publisher.return_collateral(return_addr=return_addr)

    def stop(self):
        # TODO timeout and then kill anything not stopped yet?
        if self.subscriber is not None:
            LOG.debug('stopping subscriber')
            self.subscriber.stop()
            self.subscriber.join()
        LOG.debug('stopping verifier')
        self.verifier.close()
        LOG.debug('stopping ipfs')
        self.ipfs.stop()
        LOG.info(f'Stopped {self.channel_str()} node.')

    def _build_burn_tx(self) -> Tuple[List[str], TransactionBuilder]:

        # Without this set, the FunderNode risks the entire dev wallet when
        # deploying a contract.
        tx = self.publisher.create_own_collateral()
        if tx is not None:
            self.await_tx_confirmed(tx, subscriber_too=False) # TODO remove?
        col = self.publisher.await_collateral()

        # Messages to log if/when the TX succeeds
        ch_str = self.channel_str()
        tx_msgs = []

        mint_redeemer = Redeemer(data=BurnTestTokens())
        LOG.debug(f'mint_redeemer: {mint_redeemer}')

        channel_ids = self.subscriber.current_channel_ids()
        LOG.debug(f'channel_ids: {channel_ids}')

        if len(channel_ids) == 0:
            # shouldn't normally happen
            LOG.debug(f'subscriber history:\n{pformat(self.subscriber._history)}')
            msg = 'skip burn tx because no channels to burn'
            LOG.error(msg)
            raise RuntimeError(msg)

        burn_assets = mint_channel_stt_assets(
            self.election.script.policy_id,
            -1,
            channel_ids,
        )
        LOG.debug(f'burn_assets: {burn_assets}')

        burn_txb = (
            TransactionBuilder(OGMIOS_CTX, mint=burn_assets)
            .add_minting_script(script=self.election.script.mint_script, redeemer=mint_redeemer)
        )

        burn_txb.collaterals.append(col)

        for channel_id in channel_ids:
            ch_str = channel_id_to_string(channel_id)
            utxo = self.subscriber.current_utxo(channel_id)
            LOG.debug(f'{ch_str} STT UTXO to spend: {utxo}')
            spend_redeemer = Redeemer(data=BurnTestTokens())
            burn_txb = burn_txb.add_script_input(
                utxo,
                script=self.election.script.spend_script,
                redeemer=spend_redeemer
            )
            tx_msgs.append(f'{ch_str} burned {ch_str} channel STT and recovered fee pool ADA.')

        LOG.debug('burn_txb:\n%s\n' % pformat(burn_txb))

        return (tx_msgs, burn_txb)

    def burn_test_tokens(self):
        """Clean up test tokens.

        WARNING: The on-chain code lets anyone do this, not just the admin or funder.
        BurnTestTokens should be removed before production use.
        """
        if not 'burntesttokens' in EGC_PLUTUS_MODE:
            err = f"burn_test_tokens does not work in EGC_PLUTUS_MODE={EGC_PLUTUS_MODE}"
            LOG.error(err)
            raise RuntimeError(err)
        # if self.election is None:
        #     raise Exception('init_election must be called before burn_test_tokens')
        funder_addr = Address.from_primitive(self.election.deployment.funder_address)
        LOG.debug(f'funder_addr: {funder_addr}')
        if self.subscriber is None:
            raise Exception('init_subscriber must be called before burn_test_tokens')
        (tx_msgs, burn_txb) = self._build_burn_tx()
        burn_tx  = self.publisher.sign_and_submit_tx(burn_txb, change_addr=funder_addr)
        # json_path = self.election_json_path()
        for msg in tx_msgs:
            LOG.info(msg)
        ch_str = self.channel_str()
        # LOG.info(f'{ch_str} burned all test tokens and recovered fee pool ADA from {json_path}')
        return burn_tx

    def recover_all_collateral(self, keys_dir: Path) -> Transaction:
        if EGC_WALLET_MODE != 'scripted':
            err = f"recover_all_collateral requires EGC_WALLET_MODE=scripted, not '{EGC_WALLET_MODE}'"
            LOG.error(err)
            raise RuntimeError(err)
        ch_str = self.channel_str()
        errors = []
        last_tx = None # only have to wait once

        for channel_id in self.subscriber.all_channel_ids():

            # Can't use the current state because the channel may be closed.
            # But it should have either an input or output at least.
            with self.subscriber._history_lock:
                event = self.subscriber._history[channel_id][-1]
                if event.output_state:
                    state = event.output_state
                else:
                    state = event.input_state

            try:
                LOG.debug(f'state: {state}')
                pub_addr   = publisher_address(state)
                LOG.debug(f'pub_addr: {pub_addr}')
                (sk_path, pub_wallet) = load_wallet_by_address(pub_addr, keys_dir=keys_dir)
                LOG.debug(f'sk_path: {sk_path}')
                LOG.debug(f'pub_wallet: {pub_wallet}')
                tx = self.publisher.return_collateral(
                    self.publisher.wallet.addr,
                    from_wallet = pub_wallet,
                )
                if tx is not None:
                    last_tx = tx
                    LOG.info(f'{ch_str} recovered collateral from {sk_path}')
                else:
                    LOG.info(f'{ch_str} has no collateral UTXO. Already returned?')
            except Exception as e:
                LOG.exception(f'{ch_str} failed to recover collateral from {pub_addr}')
                errors.append(e)
        if errors:
            raise ExceptionGroup('recover_all_collateral had failures', errors)
        return last_tx


    def save_private_record(self, obj: Any, fname: str):
        LOG_CALL()
        LOG.debug(f'obj: {obj}')
        dpath = str(self.private_dir)
        LOG.debug(f'dpath: {dpath}')
        fname = str(fname).replace('.json', '')
        LOG.debug(f'fname: {fname}')
        serialize.to_file(obj, fname, dpath)


    # TODO rewrite with record store
    def load_private_record(self, decode_cls, fname: str):
        LOG_CALL()
        load_path = (self.private_dir / fname).with_suffix('.json')
        LOG.debug(f'load_path: {load_path}')
        data = load_path.read_bytes()
        return decode_record_data(decode_cls, data)


    def show_summary(self):
        "Show a summary so far without posting it."
        LOG_CALL()
        return self.verifier.summary_json()


    def post_summary(self):
        """Create and post an election summary (verification). The protocol for
        this isn't well defined yet. For now, the simplest rule is that each
        verifier can only post one summary, but it can be at any point in the
        election. Later, there should probably be an option to post multiple
        summaries or update previous ones as new artifacts come in.
        """
        # TODO how to handle blocked and in-progress things? just post the current/first error?
        # TODO any reason to worry about posting other records at the same time here? could post separately
        LOG_CALL()
        self.verifier.save_final_summary()
        return self.batch_post()
