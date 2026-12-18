{% extends "04_all_png.sh" %}

{% block report %}
egc election events

# check that records were fetched
time timeout 300s egc records await
find private -type f | sort

# show contests from verified manifest
egc manifest show
{% endblock %}
