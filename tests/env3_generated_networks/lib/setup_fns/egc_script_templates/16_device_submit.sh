{% extends "15_device_start.sh" %}

{% block body %}
{{ super() }}
# submit all ballots and save the info that would be returned to the voter
# TODO save vote tokens as qrcodes in qrcodes dir
# TODO vote token type with to/from json, qr
mkdir tokens
ls private/config | grep -E '^(cast|spoil)_' | while read name; do
  egc ballot submit --vote-from-json private/config/${name} --token-to-json tokens/${name}
done

# post submitted ballots
egc records list
egc records post --all # TODO handle zero records
egc records list

# finalize (cast or spoil) all ballots using saved info
ls private/config | grep -E '^spoil_' | while read name; do
  egc ballot spoil --token-from-json tokens/${name}
done
ls private/config | grep -E '^cast_' | while read name; do
  egc ballot cast --token-from-json tokens/${name}
done

# post finalized ballots
egc records list
egc records post --all # TODO handle zero records
egc records list
{% endblock %}
