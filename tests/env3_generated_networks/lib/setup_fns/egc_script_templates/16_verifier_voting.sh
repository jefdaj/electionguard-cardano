{% extends "15_sub_start.sh" %}

{% block body %}
{{ super() }}
egc phase await --phase results_tally
{% endblock %}
