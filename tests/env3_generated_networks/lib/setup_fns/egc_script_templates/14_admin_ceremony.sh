{% extends "10_admin_addsubs.sh" %}

{% block body %}
{{ super() }}
# Wait for guardians to complete the key ceremony.
egc phase await --phase config_ceremony_done
{% endblock %}

{% block summary %}
# post final summary (not more important than the others, just last)
timeout 300 egc records await
egc summary post
{% endblock %}

{% block report %}
egc election events
timeout 300 egc records await
find private -type f | sort
{% endblock %}
