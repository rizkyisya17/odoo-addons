from odoo import api, SUPERUSER_ID
from odoo.addons.scrum_prompt.hooks import configure_parameters


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    configure_parameters(env)
    params = env['ir.config_parameter'].sudo()
    if params.get_str('scrum_prompt.analyst_reasoning_effort') == 'auto':
        params.set_str('scrum_prompt.analyst_reasoning_effort', 'provider')
