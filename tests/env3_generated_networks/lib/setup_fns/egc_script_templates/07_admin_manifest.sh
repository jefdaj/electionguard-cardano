{% extends "06_admin_ipfspost.sh" %}
{% block body %}
{{ super() }}
# post first public record as a batch of one
# extra checks to make sure records list works
egc manifest create --manifest-load-json private/config/manifest.json
egc records list
egc records post
egc records await # should be immediate from the same ipfs node
{% endblock %}

{% block report %}
egc election events
find private -type f | sort
egc records list

# show contests from verified manifest
egc manifest show
{% endblock %}
