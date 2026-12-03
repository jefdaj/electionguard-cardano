{% extends "11_sub_post_ipfs.sh" %}

{% block body %}
{{ super() }}
# Key ceremony
egc phase await --phase config_ceremony_round1; egc ceremony round1
egc phase await --phase config_ceremony_round2; egc ceremony round2
egc phase await --phase config_ceremony_round3; egc ceremony round3
egc phase await --phase config_ceremony_done
{% endblock %}

{% block report %}
egc election events
timeout 300 egc records await
find private -type f | sort
{% endblock %}
