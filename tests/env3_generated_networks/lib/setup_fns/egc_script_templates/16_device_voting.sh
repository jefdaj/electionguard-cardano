{% extends "15_device_start.sh" %}

{% block body %}
{{ super() }}
# submit all ballots and save the info that would be returned to the voter
ls private/config | grep -E '^(cast|spoil)-' | while read name; do
  egc ballot submit \
    --ballot-load-json "private/config/${name}" \
    --vip-save-png "qrcodes/vip-${name/.json/.png}"
done

# post submitted ballots
egc records list
egc records post --all
egc records list

# finalize (cast or spoil) all ballots using saved info
ls private/config | grep -E '^spoil-' | while read name; do
  egc ballot spoil \
    --vip-load-png "qrcodes/vip-${name/.json/.png}" \
    --vf-save-png   "qrcodes/vf-${name/.json/.png}"
done
ls private/config | grep -E '^cast-' | while read name; do
  egc ballot cast \
    --vip-load-png "qrcodes/vip-${name/.json/.png}" \
    --vf-save-png   "qrcodes/vf-${name/.json/.png}"
done

# post finalized ballots
egc records list
egc records post --all
egc records list

# wait for admin to end voting
egc phase await --phase results_tally
{% endblock %}
