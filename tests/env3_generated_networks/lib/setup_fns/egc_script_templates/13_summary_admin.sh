{% extends "11_admin_watch_ipfs.sh" %}

{% block body %}
{{ super() }}
# make sure we have all records so far to summarize
timeout 300 egc records await

# post own (early) summary
egc summary post
# sleep 300 # TODO does this allow summaries to propagate?

# wait for subs to post theirs too
n_summaries=0
while (( n_summaries <= N_SUBS )); do
  n_summaries=$(find private/records/verified -name '*.json' | grep 4_verify | wc -l)
  sleep 10
done
{% endblock %}

{% block report %}
egc election events
timeout 300 egc records await
find private -type f | sort
{% endblock %}
