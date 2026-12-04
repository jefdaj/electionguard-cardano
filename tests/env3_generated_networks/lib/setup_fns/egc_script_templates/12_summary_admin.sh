{% extends "11_admin_watch_ipfs.sh" %}

{% block body %}
{{ super() }}
# post own (early) summary
timeout 300 egc records await
egc summary post

# wait for subs to post theirs too
n_posted=0
while (( n_posted < N_SUBS+1 )); do
  n_posted=$(find private/records/verified -name '*.json' | grep 4_summary | wc -l)
  sleep 10
done
{% endblock %}

{% block report %}
egc election events
timeout 300 egc records await
find private -type f | sort
{% endblock %}
