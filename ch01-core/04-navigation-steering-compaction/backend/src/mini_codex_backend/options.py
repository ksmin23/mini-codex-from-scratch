"""Small reviewed capability subset, not an account entitlement or latency guarantee."""
MODELS = {
    'gpt-6-astra': ['low', 'medium', 'high', 'xhigh', 'max'],
    'gpt-6.1-sol': ['low', 'medium', 'high', 'xhigh', 'max'],
}
TIERS = ['auto', 'default', 'fast']


def capabilities(configured_model):
    models = {key: {'reasoning_efforts': [None, *efforts], 'service_tiers': TIERS}
              for key, efforts in MODELS.items()}
    if configured_model not in models:
        # Preserve existing custom-model config; its unreviewed overrides stay disabled.
        models[configured_model] = {'reasoning_efforts': [None], 'service_tiers': ['auto']}
    return models


def validate_options(model, effort, tier):
    if not isinstance(model, str) or not model.strip() or len(model) > 128:
        raise ValueError('model: expected a nonempty model ID (max 128 characters)')
    if effort is not None and (not isinstance(effort, str) or effort not in MODELS.get(model, [])):
        raise ValueError('model_reasoning_effort: unsupported model/effort combination')
    if not isinstance(tier, str) or tier not in (TIERS if model in MODELS else ['auto']):
        raise ValueError('service_tier: unsupported model/tier combination')


def agent_options(settings, *, creating=False):
    options = {'model': settings['model'], 'reasoning': {'effort': settings['model_reasoning_effort']},
            'service_tier': 'priority' if settings['service_tier'] == 'fast' else settings['service_tier']}

    if creating:
        options['compaction'] = {'async': settings.get('compaction_async', True)}
    return options
