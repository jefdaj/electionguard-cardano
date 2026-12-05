{% extends "11_sub_post_ipfs.sh" %}

{% block body %}
{{ super() }}
egc device announce
{% endblock %}

{% block report %}
egc election events
timeout 300 egc records await
find private -type f | sort
{% endblock %}
