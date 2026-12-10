{% extends "14_admin_announce.sh" %}

{% block body %}
{{ super() }}
egc election start
egc phase await --phase voting
{% endblock %}
