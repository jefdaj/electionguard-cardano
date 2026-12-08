{% extends "04_all_png.sh" %}

{% block report %}
egc election events
egc ipfs show | jq '.channel_nodes'
{% endblock %}
