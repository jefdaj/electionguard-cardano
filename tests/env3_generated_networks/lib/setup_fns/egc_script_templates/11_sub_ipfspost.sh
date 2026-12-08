{% extends "10_sub_request.sh" %}

{% block body %}
{{ super() }}
# Post ipfs peer_id + 8 addr hints on chain.
# !!WARNING!! By default this will post your current home IP address on chain.
# That should be fine for election officials, but may be surprising if you're
# just checking out a demo to see how it works.
egc ipfs post
{% endblock %}

{% block report %}
egc election events

# check that other publishers' peer_ids are picked up
# (at least the ones that have been published so far)
egc ipfs show

timeout 300 egc records await
find private -type f | sort
{% endblock %}
