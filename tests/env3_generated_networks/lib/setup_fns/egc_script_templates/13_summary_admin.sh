{% extends "11_admin_watch_ipfs.sh" %}

{% block body %}
{{ super() }}
# wait for subs to post their summaries (probably not necessary)
n_summaries=0
while (( n_summaries < N_SUBS )); do
  sleep 10
  n_summaries=$(find private/records/verified -name '*.json' | grep 4_verify | wc -l)
done
echo "all subchannel summaries posted"
{% endblock %}

{% block summary %}
# post final summary (not more important than the others, just last)
timeout 300 egc records await
egc summary post
{% endblock %}

{% block report %}
egc election events
timeout 300 egc records await
find private -type f | sort
{% endblock %}
