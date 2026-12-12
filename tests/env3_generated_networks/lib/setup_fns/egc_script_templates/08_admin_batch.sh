{% extends "06_admin_ipfspost.sh" %}

{% block body %}
{{ super() }}
# first proper batch: post 2 records and advance phase
egc manifest create --manifest-load-json private/config/manifest.json
egc ceremony create --ceremony-load-json private/config/ceremony.json
egc records list
egc records post --advance-phase config_onboarding
egc records await # should be immediate
{% endblock %}

{% block report %}
egc election events
find private -type f | sort
egc records list
{% endblock %}
