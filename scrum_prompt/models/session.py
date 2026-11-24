import json
import re
from datetime import datetime, time, timezone

import pytz

from markupsafe import Markup, escape

from odoo import fields, models
from odoo.fields import Command
from odoo.exceptions import AccessError, UserError

from ..services import ai
from ..services.context import command_name, conversation_language, literal_pattern, source_context
from ..services.analyst import build_evidence, compact_metadata, subject_matches, validate_analysis
from ..services.runtime import resolve_sources


class ScrumPromptSession(models.Model):
    _name = 'scrum.prompt.session'
    _description = 'Scrum Prompt Conversation'
    _order = 'id desc'

    user_id = fields.Many2one('res.users', required=True, default=lambda self: self.env.user, ondelete='cascade', index=True)
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company)
    messages = fields.Text(default='[]', required=True)
    last_request_id = fields.Char()
    last_result = fields.Text()

    def _reply(self, prompt, request_id):
        self.ensure_one()
        mode = command_name(prompt)
        if not mode:
            return {'message': 'Not Available', 'tasks': []}
        # Serialize requests and make retrying the last request idempotent.
        self.env.cr.execute('SELECT id FROM scrum_prompt_session WHERE id = %s FOR UPDATE', [self.id])
        self.invalidate_recordset()
        if self.last_request_id == request_id and self.last_result:
            return json.loads(self.last_result)
        history = json.loads(self.messages)
        if len(history) >= 40:
            raise UserError('Percakapan mencapai batas 40 pesan. Mulai chat baru.')
        history.append({'role': 'user', 'content': prompt})
        # Each command has its own history: a /scrum instruction must never become
        # an instruction to create tasks while analysing, or vice versa.
        mode_history = []
        active_mode = None
        for message in history:
            if message['role'] == 'user':
                active_mode = command_name(message['content'])
            if active_mode == mode:
                mode_history.append(message)
        params = self.env['ir.config_parameter'].sudo()
        config = {key: params.get_str('scrum_prompt.' + key, '') for key in (
            'base_url', 'api_key', 'model', 'ai_timeout', 'analyst_context_chars', 'analyst_reasoning_effort',
        )}
        try:
            ai.validate_configuration(config)
            source_config = self._source_configuration()
            config.update({'addons_paths': source_config['paths'],
                           '_installed_addons': source_config['installed'],
                           '_module_paths': source_config['module_paths']})
            query = '\n'.join(m['content'] for m in mode_history if m['role'] == 'user')
            if mode == 'analyst':
                response = self._analyse(config, mode_history, query)
            else:
                context = source_context(config['addons_paths'], query,
                                         installed=config['_installed_addons'], module_paths=config['_module_paths'])
                result = ai.complete(config, mode_history, context)
        except (ValueError, OSError) as exc:
            raise UserError(str(exc)) from None
        if mode == 'scrum':
            if result['question']:
                response = {'message': result['question'], 'tasks': []}
            else:
                # All mutations rollback if any task/user/project fails.
                with self.env.cr.savepoint():
                    response = self._create_tasks(result['tasks'], mode_history)
        history.append({'role': 'assistant', 'content': response['message']})
        self.sudo().write({
            'messages': json.dumps(history, ensure_ascii=False),
            'last_request_id': request_id,
            'last_result': json.dumps(response, ensure_ascii=False),
        })
        return response

    def _source_configuration(self):
        import odoo.addons
        from odoo.modules.module import Manifest

        # Only installed module names are read with elevated access, never
        # business records. Both config parameters and module state belong to
        # self.env.cr.dbname: the current request's database.
        installed = self.env['ir.module.module'].sudo().search([('state', '=', 'installed')]).mapped('name')
        def locate(name):
            manifest = Manifest.for_addon(name)
            return manifest.path if manifest else None
        return resolve_sources(installed, list(odoo.addons.__path__), locate)

    def _analyse(self, config, history, query):
        evidence = build_evidence(config['addons_paths'], query, config['_installed_addons'],
                                  limit=ai.analyst_context_budget(config), module_paths=config['_module_paths'])
        latest = next((m['content'] for m in reversed(history) if m['role'] == 'user'), query)
        if not evidence['has_evidence'] or not subject_matches(latest, evidence['text']):
            return {'message': 'Unavailable', 'tasks': [], 'mode': 'analyst', 'sources': []}
        runtime = self._analyst_metadata(evidence['models'], evidence['terms'])
        result = ai.complete_analysis(config, history, evidence['text'] + '\nRUNTIME METADATA:\n' + compact_metadata(runtime))
        return validate_analysis(result, evidence['sources'])

    def _analyst_metadata(self, model_names, terms):
        schema = []
        accessible_models = set()
        for name in model_names[:20]:
            model = self.env.get(name)
            if model is None or not model.has_access('read'):
                continue
            accessible_models.add(name)
            visible = model.fields_get(attributes=['string', 'type', 'readonly', 'required', 'store', 'related'])
            selected = []
            ranked_fields = sorted(visible.items(), key=lambda item: -sum(
                4 if term == item[0] else 1 for term in terms
                if term in (item[0] + ' ' + str(item[1].get('string', ''))).lower()
            ))
            for field_name, description in ranked_fields:
                if not any(term in (field_name + ' ' + str(description.get('string', ''))).lower() for term in terms):
                    continue
                field = model._fields[field_name]
                compute = field.compute
                selected.append({
                    'name': field_name, **description,
                    'compute': compute if isinstance(compute, str) else getattr(compute, '__name__', None),
                    'related': (field.related.split('.') if isinstance(field.related, str) else list(field.related)) if field.related else None,
                })
                if len(selected) >= 15:
                    break
            schema.append({'model': name, 'fields': selected})
        menus = []
        try:
            menu_model = self.env['ir.ui.menu']
            visible_ids = menu_model._visible_menu_ids()
            for menu in menu_model.browse(sorted(visible_ids)):
                action = menu.action
                if not action or action._name != 'ir.actions.act_window' or action.res_model not in accessible_models:
                    continue
                menus.append({'path': menu.display_name, 'model': action.res_model,
                              'domain': str(action.domain or '')[:1000], 'context': str(action.context or '')[:1000]})
                if len(menus) >= 25:
                    break
        except AccessError:
            menus = [{'status': 'Metadata menu tidak dapat dibaca oleh user ini.'}]
        return {'company': self.env.company.name, 'models': schema, 'visible_menus': menus,
                'business_record_values': 'Tidak dibaca; tidak ada nominal/record personal dalam snapshot.'}

    def _create_tasks(self, tasks, history):
        language = conversation_language(history)
        def say(indonesian, english):
            return english if language == 'en' else indonesian
        explicit = '\n'.join(m['content'] for m in history if m['role'] == 'user').casefold()
        # Resolve every assignee before creating anything. Never guess between users.
        users_by_name = {}
        missing = []
        for task in tasks:
            for name in task['assignees']:
                if name in users_by_name:
                    continue
                if not re.search(r'(?<!\w)' + re.escape(name.casefold()) + r'(?!\w)', explicit):
                    return {'message': say('Mohon sebutkan nama lengkap atau login assignee secara eksplisit di prompt.',
                                           'Please explicitly provide the assignee full name or login in your prompt.'), 'tasks': []}
                users = self.env['res.users'].search([
                    ('share', '=', False), ('company_ids', 'in', self.env.company.id),
                    '|', ('login', '=ilike', literal_pattern(name)), ('name', '=ilike', literal_pattern(name)),
                ], limit=2)
                if len(users) > 1:
                    return {'message': say('Assignee "%s" ambigu. Sebutkan login yang unik.',
                                           'Assignee "%s" is ambiguous. Provide a unique login.') % name, 'tasks': []}
                if users:
                    users_by_name[name] = users
                else:
                    missing.append(name)
        if missing and not self.env.user.has_group('base.group_system'):
            return {'message': say('User %s belum ditemukan. Administrator perlu membuat user tersebut; atau pilih login user internal yang sudah ada.',
                                   'User %s was not found. Ask an administrator to create the user, or choose an existing internal user login.') % ', '.join(missing), 'tasks': []}
        for name in set(missing):
            # Only administrators may provision users. Login must be supplied explicitly.
            if '@' not in name or ' ' in name:
                return {'message': say('User "%s" belum ada. Sebutkan email/login berbentuk email untuk membuat user baru.',
                                       'User "%s" does not exist. Provide an email address as the login to create a new user.') % name, 'tasks': []}
            existing = self.env['res.users'].sudo().with_context(active_test=False).search([('login', '=ilike', literal_pattern(name))], limit=1)
            if existing:
                return {'message': say('Login "%s" sudah dipakai user nonaktif, portal, atau perusahaan lain. Pilih user internal aktif yang dapat mengakses perusahaan ini.',
                                       'Login "%s" belongs to an inactive, portal, or other-company user. Choose an active internal user with access to this company.') % name, 'tasks': []}
        for name in set(missing):
            users_by_name[name] = self.env['res.users'].with_context(no_reset_password=True).create({
                'name': name.split('@')[0], 'login': name, 'email': name,
                'company_id': self.env.company.id,
                'company_ids': [Command.set([self.env.company.id])],
                'group_ids': [Command.set([self.env.ref('project.group_project_user').id])],
            })
        created = []
        for item in tasks:
            projects = self.env['project.project'].search([
                ('name', '=ilike', literal_pattern(item['project'])),
                ('company_id', 'in', [False, self.env.company.id]),
                ('is_template', '=', False),
            ], limit=2)
            if len(projects) > 1:
                raise UserError(say('Ada beberapa project bernama "%s". Gunakan nama project yang unik.',
                                    'Multiple projects are named "%s". Use a unique project name.') % item['project'])
            project = projects or self.env['project.project'].create({
                'name': item['project'], 'company_id': self.env.company.id,
            })
            tags = self.env['project.tags']
            for name in item['tags']:
                tags |= tags.search([('name', '=ilike', literal_pattern(name))], limit=1) or tags.create({'name': name})
            assignees = self.env['res.users']
            for name in item['assignees']:
                assignees |= users_by_name[name]
            task = self.env['project.task'].create({
                'name': item['title'], 'project_id': project.id,
                'user_ids': [Command.set(assignees.ids)],
                'tag_ids': [Command.set(tags.ids)],
                'date_deadline': pytz.timezone(self.env.user.tz or 'UTC').localize(datetime.combine(
                    datetime.strptime(item['deadline'], '%Y-%m-%d').date(), time(23, 59, 59),
                )).astimezone(timezone.utc).replace(tzinfo=None) if item['deadline'] else False,
                'description': Markup('<div style="white-space:pre-wrap">%s</div>') % escape(item['description']),
            })
            created.append({
                'id': task.id, 'name': task.name, 'project': project.name,
                'assignees': assignees.mapped('name'), 'tags': tags.mapped('name'),
                'deadline': item['deadline'], 'description': item['description'],
                'url': '/odoo/project.task/%s' % task.id,
            })
        message = say('%s task developer berhasil dibuat.' % len(created),
                      '%s developer task%s created successfully.' % (len(created), '' if len(created) == 1 else 's'))
        return {'message': message, 'tasks': created}
