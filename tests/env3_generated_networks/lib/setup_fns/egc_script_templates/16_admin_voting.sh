{% extends "15_admin_start.sh" %}

{% block body %}
{{ super() }}
# wait until all ballots have been finalized
await_n_files 1 'private/records/verified/2_ballots/2_cast/ballot-*.json'
await_n_files 1 'private/records/verified/2_ballots/3_spoiled/ballot-*.json'
timeout 900 egc records await
n_ballots=$(ls private/records/verified/2_ballots/1_submitted | wc -l)
await_n_files $n_ballots 'private/records/verified/2_ballots/[23]_*/ballot-*.json'

# officially end voting
egc phase advance --phase results_tally
{% endblock %}
