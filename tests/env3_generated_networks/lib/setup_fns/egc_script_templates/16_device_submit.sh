{% extends "15_device_start.sh" %}

{% block body %}
{{ super() }}
# submit all ballots and save the info that would be returned to the voter
mkdir votes
ls config | grep -E '^(cast|spoil)_' | while read name; do
  answer="$(cat config/${name} | jq '.answer')"
  egc ballot submit --answer "$answer" | jq > votes/${name}
done

# post submitted ballots on chain
egc records list
egc records post --all
egc records list

# finalize (cast or spoil) all ballots using saved info
ls config | grep -E '^spoil_' | while read name; do
  finalize_token="$(cat votes/${name} | jq '.finalize_token')"
  egc ballot spoil --finalize-token "$finalize_token"
done
ls config | grep -E '^cast_' | while read name; do
  finalize_token="$(cat votes/${name} | jq '.finalize_token')"
  egc ballot cast --finalize-token "$finalize_token"
done

# post finalized ballots on chain
egc records list
egc records post --all
egc records list
{% endblock %}
