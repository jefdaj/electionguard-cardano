{% extends "15_device_start.sh" %}

{% block body %}
{{ super() }}
# submit all ballots and save the info that would be returned to the voter
# TODO ballot token type with to/from json, qr
ls private/config | grep -E '^(cast|spoil)_' | while read name; do
  egc ballot submit \
    --ballot-load-json "private/config/${name}" \
    --token-save-png "qrcodes/${name/.json/.png}"
done

# post submitted ballots
egc records list
egc records post --all # TODO handle zero records
egc records list

# finalize (cast or spoil) all ballots using saved info
ls private/config | grep -E '^spoil_' | while read name; do
  egc ballot spoil --token-load-png "qrcodes/${name/.json/.png}"
done
ls private/config | grep -E '^cast_' | while read name; do
  egc ballot cast --token-load-png "qrcodes/${name/.json/.png}"
done

# post finalized ballots
egc records list
egc records post --all # TODO handle zero records
egc records list
{% endblock %}
