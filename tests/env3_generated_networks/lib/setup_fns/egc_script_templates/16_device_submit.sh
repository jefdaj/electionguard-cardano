{% extends "11_sub_ipfspost.sh" %}
# {% extends "15_guardian_start.sh" %}

{% block body %}
{{ super() }}
egc device announce

# submit all ballots and save the info that would be returned to the voter
ls private/config | grep -E '^(cast|spoil)-' | while read name; do
  egc ballot submit \
    --ballot-load-json "private/config/${name}" \
    --vip-save-png "qrcodes/vip-${name/.json/.png}"
done

# post submitted ballots
egc records list
egc records post --all # TODO handle zero records
egc records list

# finalize (cast or spoil) all ballots using saved info
# TODO vip needs to include the ballot id too, right?
ls private/config | grep -E '^spoil-' | while read name; do
  egc ballot spoil --vip-load-png "qrcodes/vip-${name/.json/.png}"
done
ls private/config | grep -E '^cast-' | while read name; do
  egc ballot cast --vip-load-png "qrcodes/vip-${name/.json/.png}"
done

# post finalized ballots
egc records list
egc records post --all # TODO handle zero records
egc records list
{% endblock %}
