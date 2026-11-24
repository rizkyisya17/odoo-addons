import json
import uuid

from odoo import http
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.http import request
from werkzeug.exceptions import Forbidden

from ..services.context import command_name, has_command


class ScrumPromptController(http.Controller):
    def _authorize(self, mode=None):
        if not request.env.user.has_group('base.group_user'):
            raise Forbidden('Workspace memerlukan user internal Odoo.')
        if mode == 'scrum' and not request.env.user.has_group('project.group_project_user'):
            raise Forbidden('/scrum memerlukan akses Project User.')

    @http.route('/scrum_prompt', type='http', auth='user', methods=['GET'])
    def chat(self, **kwargs):
        self._authorize()
        return request.render('scrum_prompt.chat', {'title': 'Scrum Prompt'})

    @http.route('/scrum_prompt/start', type='http', auth='user', methods=['POST'], csrf=True)
    def start(self, **kwargs):
        self._authorize()
        session = request.env['scrum.prompt.session'].sudo().create({
            'user_id': request.env.uid, 'company_id': request.env.company.id,
        })
        return request.make_json_response({'session_id': session.id})

    @http.route('/scrum_prompt/message', type='http', auth='user', methods=['POST'], csrf=True)
    def message(self, prompt='', session_id='', request_id='', **kwargs):
        self._authorize()
        # Validate before configuration, source access, AI calls, or database writes.
        if not has_command(prompt):
            return request.make_json_response({'message': 'Not Available', 'tasks': []})
        self._authorize(command_name(prompt))
        if len(prompt) > 12000:
            return request.make_json_response({'error': 'Prompt maksimum 12.000 karakter.'}, status=400)
        try:
            uuid.UUID(request_id)
            sessions = request.env['scrum.prompt.session']
            if session_id:
                session = sessions.search([
                    ('id', '=', int(session_id)), ('user_id', '=', request.env.uid),
                    ('company_id', '=', request.env.company.id),
                ], limit=1)
                if not session:
                    raise AccessError('Percakapan tidak ditemukan atau tidak dapat diakses.')
            else:
                session = sessions.sudo().create({
                    'user_id': request.env.uid, 'company_id': request.env.company.id,
                }).with_env(request.env)
            with request.env.cr.savepoint():
                result = session._reply(prompt, request_id)
            result['session_id'] = session.id
            return request.make_json_response(result)
        except (UserError, AccessError, ValidationError) as exc:
            return request.make_json_response({'error': str(exc)}, status=400)
        except (ValueError, TypeError):
            return request.make_json_response({'error': 'ID permintaan atau percakapan tidak valid.'}, status=400)

    @http.route('/scrum_prompt/history', type='http', auth='user', methods=['POST'], csrf=True)
    def history(self, session_id='', **kwargs):
        self._authorize()
        try:
            session = request.env['scrum.prompt.session'].search([
                ('id', '=', int(session_id)), ('user_id', '=', request.env.uid),
                ('company_id', '=', request.env.company.id),
            ], limit=1)
        except (TypeError, ValueError):
            session = request.env['scrum.prompt.session']
        return request.make_json_response({
            'messages': json.loads(session.messages) if session else [],
            'last_result': json.loads(session.last_result) if session and session.last_result else None,
        })
