{% extends "15_sub_start.sh" %}

{% block body %}
{{ super() }}
# wait for admin to end voting
egc phase await --phase results_tally
{% endblock %}
