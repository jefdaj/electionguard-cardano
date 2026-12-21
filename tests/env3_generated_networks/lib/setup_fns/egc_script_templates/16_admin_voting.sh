{% extends "15_admin_start.sh" %}

{% block body %}
{{ super() }}
# wait until all ballots have been finalized
n_ballots=$(ls private/config | grep -E '^(cast|spoil)-' | wc -l)
while sleep 30; do
  n_finalized=$(ls qrcodes | grep -E '^vf-(cast|spoil)-' | wc -l)
  [[ $n_finalized == $n_ballots ]] && break
done

# officially end voting
egc phase advance --phase results_tally
{% endblock %}
