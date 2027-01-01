<div align="center">
 
![](.github/electionguard-cardano-logo-v4-transparent.png)

ElectionGuard + Cardano
=======================
</div>


## Catalyst

Close-out materials:

* [Close-out video](https://www.youtube.com/watch?v=cRsrwABmkyA)
* [Close-out report](./catalyst/close-out/fund13-closeout-report.pdf)
* [Surveys](./catalyst/close-out/)

See [catalyst/](catalyst/) for all the other details.


## Dev QuickStart

First, build/download the Nix dependencies + Docker images:

```
$ nix develop
$ ./devops/load-images.sh
```

You'll also want to sync your Cardano node before trying to run the tests.
This can take a while the first time. It downloads ~16G of data.

```
$ nix develop
$ cd tests/env2_minimal_network
$ arion up
```

Check Ogmios at [http://localhost:1337](). Once it says 100% synced, Ctrl-C to
shut down the containers, then `cd` back to the top level.

In the meantime, the last thing you need is a dev wallet with funds from the faucet.
It should be named "dev" and live at `./keys/dev.sk`:

```
$ nix develop
$ python
Python 3.13.16 (main, Sep 30 2026, 18:57:20) [GCC 16.2.0] on linux
Type "help", "copyright", "credits" or "license" for more information.
>>> import egc
>>> egc.create_wallet(name='dev')
Running in test mode, so all keys will be logged to /home/jefdaj/myrepos/electionguard-cardano/keys/wallets.log

    Your new Preview testnet key "dev (Generated EGC wallet)" is here:

    /home/jefdaj/myrepos/electionguard-cardano/keys/dev.sk

    You can load it in Python like this:

    wallet = Wallet.from_sk_path("/home/jefdaj/myrepos/electionguard-cardano/keys/dev.sk")

    Its public address is: addr_test1vz5aqmhnvpg7g7l8jy40cxmhrf6p94h8k0k3ufgljwerdwqgdshu6

    If this is your main dev wallet, go fund that address with tADA from the
    faucet before running any tests:
    https://docs.cardano.org/cardano-testnets/tools/faucet

    If you don't, local tests will still work but testnet tests will fail.

Wallet(addr=addr_test1vz5aqmhnvpg7g7l8jy40cxmhrf6p94h8k0k3ufgljwerdwqgdshu6, vkh=581ca9d06ef3…)
```

Once you have everything set up, running the tests is straightforward:

```
$ nix develop
$ ./devops/test.sh
```

You can pass additional pytest args to the test script to control it: `-x`, `-k <some string>`, `-vv`, etc.
The entire test suite might take a few hours to run if you don't specify `-k <something specific>`.

Finally, I use these to monitor progress of the long running tests:

- `./devops/watch-logs.sh`
- `./devops/watch-docker.sh`

