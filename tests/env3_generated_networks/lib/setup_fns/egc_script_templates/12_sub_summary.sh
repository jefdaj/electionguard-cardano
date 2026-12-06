{% extends "11_sub_ipfspost.sh" %}

{% block body %}
{{ super() }}
egc phase await --phase config_ceremony_round1
{% endblock %}

{% block summary %}
# post summary
timeout 300 egc records await
egc summary post
{% endblock %}

{% block report %}
egc election events
timeout 300 egc records await
find private -type f | sort
{% endblock %}
