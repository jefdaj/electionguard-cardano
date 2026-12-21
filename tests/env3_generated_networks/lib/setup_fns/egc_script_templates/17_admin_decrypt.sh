{% extends "16_admin_voting.sh" %}

{% block body %}
{{ super() }}
# homomorphically combine cast ballots into a tally,
# post it, and advance to decryption phase
egc tally create
egc records post --advance-phase results_decrypt_shares

# once guardians have posted shares:
# combine them, post final decrypted versions, advance
egc phase await --phase results_decrypt_combine
egc tally   combine-shares # TODO spoiled first?
egc spoiled combine-shares
egc records post --all --advance-phase verify # TODO ok to skip results_decrypt_done?
{% endblock %}
