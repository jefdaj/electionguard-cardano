{% extends "11_sub_post_ipfs.sh" %}

{% block body %}
{{ super() }}
egc phase await --phase config_ceremony_round1
{% endblock %}

{% block summary %}
# post on-chain summary
timeout 300 egc records await
egc summary post
# TODO sleep here to allow time for propagation?
{% endblock %}

{% block report %}
egc election events
timeout 300 egc records await
find private -type f | sort
{% endblock %}
