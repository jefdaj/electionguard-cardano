{% extends "14_sub_announce.sh" %}

{% block body %}
{{ super() }}
egc phase await --phase voting
{% endblock %}
