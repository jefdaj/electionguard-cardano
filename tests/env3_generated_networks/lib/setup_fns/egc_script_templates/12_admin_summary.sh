{% extends "10_admin_addsubs.sh" %}

{% block body %}
{{ super() }}
# wait for subs to post their summaries (probably not necessary)
await_n_files $N_SUBS 'private/records/verified/4_verify/*.json'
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
