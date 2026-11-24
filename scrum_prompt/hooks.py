def post_init_hook(env):
    """AI credentials are supplied only through Odoo Settings."""
    configure_parameters(env)


def configure_parameters(env, repair_paths=False):
    # Keep the legacy argument for older migration scripts; paths are never seeded.
    params = env['ir.config_parameter'].sudo()
    defaults = {
        'ai_timeout': '90',
        'analyst_context_chars': '24000',
        'analyst_reasoning_effort': 'provider',
    }
    for key, value in defaults.items():
        if not params.get_str('scrum_prompt.' + key):
            params.set_str('scrum_prompt.' + key, value)
