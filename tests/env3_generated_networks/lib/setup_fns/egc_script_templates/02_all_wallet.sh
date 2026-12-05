{% extends "01_all_base.sh" %}

{% block body %}
{{ super() }}
# create a wallet
egc wallet create --description '{{ node_name }}'
{% endblock %}

{% block report %}
egc wallet show # | jq
{% endblock %}
