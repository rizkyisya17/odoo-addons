from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    scrum_base_url = fields.Char(string='AI Base URL', config_parameter='scrum_prompt.base_url')
    scrum_api_key = fields.Char(string='AI API Key', config_parameter='scrum_prompt.api_key', groups='base.group_system')
    scrum_model = fields.Char(string='AI Model', config_parameter='scrum_prompt.model')
    scrum_ai_timeout = fields.Integer(string='AI Timeout (seconds)', default=90, config_parameter='scrum_prompt.ai_timeout')
    scrum_analyst_context_chars = fields.Integer(string='Analyst Source Budget (characters)', default=24000,
                                               config_parameter='scrum_prompt.analyst_context_chars')
    scrum_analyst_reasoning_effort = fields.Selection([
        ('provider', 'Provider default'),
        ('low', 'Low'), ('high', 'High'), ('max', 'Max'),
    ], string='Analyst Reasoning Effort', default='provider', config_parameter='scrum_prompt.analyst_reasoning_effort')
    scrum_runtime_database = fields.Char(string='Active database', compute='_compute_scrum_runtime', groups='base.group_system')

    def _compute_scrum_runtime(self):
        for settings in self:
            settings.scrum_runtime_database = self.env.cr.dbname
