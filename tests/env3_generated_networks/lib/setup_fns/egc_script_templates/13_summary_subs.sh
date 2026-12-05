{% extends "11_sub_post_ipfs.sh" %}

{% block body %}
{{ super() }}
egc phase await --phase config_ceremony_round1

# post (early) summary
timeout 300 egc records await
egc summary post
sleep 300 # TODO does this allow summaries to propagate?
{% endblock %}

{% block report %}
egc election events
timeout 300 egc records await
find private -type f | sort
{% endblock %}
