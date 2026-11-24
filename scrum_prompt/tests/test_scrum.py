import uuid
from unittest.mock import patch

from psycopg2 import IntegrityError

from odoo.fields import Command
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestScrumPrompt(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.analyst = cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Scrum Analyst Test', 'login': 'scrum_analyst_test',
            'group_ids': [Command.set([cls.env.ref('project.group_project_manager').id])],
            'company_id': cls.env.company.id,
            'company_ids': [Command.set(cls.env.company.ids)],
        })
        cls.other = cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Other Analyst Test', 'login': 'scrum_other_test',
            'group_ids': [Command.set([cls.env.ref('project.group_project_user').id])],
            'company_id': cls.env.company.id,
            'company_ids': [Command.set(cls.env.company.ids)],
        })

    def test_task_created_with_current_user_rights(self):
        session = self.env['scrum.prompt.session'].create({'user_id': self.analyst.id}).with_user(self.analyst)
        result = session._create_tasks([{
            'title': 'Test discount approval', 'project': 'Scrum Test Project',
            'assignees': [self.analyst.login], 'tags': ['Scrum Test'], 'deadline': None,
            'description': '<script>alert(1)</script> Inherit sale.order.',
        }], [{'role': 'user', 'content': '/scrum approval assign ke ' + self.analyst.login}])
        task = self.env['project.task'].browse(result['tasks'][0]['id'])
        self.assertEqual(task.user_ids, self.analyst)
        self.assertEqual(task.project_id.name, 'Scrum Test Project')
        self.assertNotIn('<script>', task.description)

    def test_missing_explicit_assignee_does_not_create(self):
        session = self.env['scrum.prompt.session'].create({'user_id': self.analyst.id}).with_user(self.analyst)
        result = session._create_tasks([{
            'title': 'Do not create', 'project': 'Odoo', 'assignees': [self.analyst.login],
            'description': 'Test', 'tags': [], 'deadline': None,
        }], [{'role': 'user', 'content': '/scrum approval'}])
        self.assertEqual(result['tasks'], [])

    def test_other_analyst_cannot_read_session(self):
        session = self.env['scrum.prompt.session'].create({'user_id': self.analyst.id})
        with self.assertRaises(AccessError):
            session.with_user(self.other).read(['messages'])

    def test_scrumpt_creates_real_project_task(self):
        session = self.env['scrum.prompt.session'].create({'user_id': self.analyst.id}).with_user(self.analyst)
        task_data = {'title': 'Alias approval task', 'project': 'Alias Test Project',
                     'assignees': [self.analyst.login], 'tags': [], 'deadline': None,
                     'description': 'Require approval before confirming the order.'}
        module = 'odoo.addons.scrum_prompt.models.session.'
        with patch(module + 'ai.validate_configuration', return_value=None), \
             patch(module + 'source_context', return_value='source'), \
             patch(module + 'ai.complete', return_value={'question': '', 'tasks': [task_data]}):
            result = session._reply('/scrumpt Create an approval task assigned to ' + self.analyst.login, str(uuid.uuid4()))
        task = self.env['project.task'].browse(result['tasks'][0]['id'])
        self.assertTrue(task.exists())
        self.assertEqual(task.user_ids, self.analyst)
        self.assertEqual(task.description.count('Require approval'), 1)
        self.assertEqual(result['message'], '1 developer task created successfully.')

    def test_retry_does_not_call_provider_twice(self):
        session = self.env['scrum.prompt.session'].create({'user_id': self.analyst.id}).with_user(self.analyst)
        request_id = str(uuid.uuid4())
        module = 'odoo.addons.scrum_prompt.models.session.'
        with patch(module + 'ai.validate_configuration', return_value=None), patch(module + 'source_context', return_value='source'), patch(module + 'ai.complete', return_value={'question': 'Siapa assignee?', 'tasks': []}) as provider:
            first = session._reply('/scrum approval', request_id)
            second = session._reply('/scrum approval', request_id)
        self.assertEqual(first, second)
        provider.assert_called_once()

    def test_analyst_cannot_call_task_creation_and_has_separate_history(self):
        session = self.env['scrum.prompt.session'].create({
            'user_id': self.analyst.id,
            'messages': '[{"role":"user","content":"/scrum create task"},{"role":"assistant","content":"Who is assignee?"}]',
        }).with_user(self.analyst)
        module = 'odoo.addons.scrum_prompt.models.session.'
        with patch(module + 'ai.validate_configuration', return_value=None), \
             patch.object(type(session), '_analyse', return_value={'message': 'Analisa', 'tasks': [], 'mode': 'analyst'}) as analyse, \
             patch.object(type(session), '_create_tasks') as create_tasks, \
             patch(module + 'ai.complete') as scrum_provider:
            response = session._reply('/analyst gaji employee', str(uuid.uuid4()))
        self.assertEqual(response['tasks'], [])
        create_tasks.assert_not_called()
        scrum_provider.assert_not_called()
        analyst_history = analyse.call_args.args[1]
        self.assertEqual(analyst_history, [{'role': 'user', 'content': '/analyst gaji employee'}])

    def test_batch_rolls_back_when_later_task_fails(self):
        session = self.env['scrum.prompt.session'].create({'user_id': self.analyst.id}).with_user(self.analyst)
        task = {
            'title': 'Scrum batch must rollback', 'project': 'Scrum Rollback Project',
            'assignees': [self.analyst.login], 'tags': [], 'deadline': None, 'description': 'Test',
        }
        module = 'odoo.addons.scrum_prompt.models.session.'
        with patch(module + 'ai.validate_configuration', return_value=None), patch(module + 'source_context', return_value='source'), patch(module + 'ai.complete', return_value={'question': '', 'tasks': [task, dict(task, title=False)]}):
            with self.assertRaises((ValidationError, IntegrityError)):
                session._reply('/scrum assign ke ' + self.analyst.login, str(uuid.uuid4()))
        self.assertFalse(self.env['project.task'].search([('name', '=', task['title'])]))
        self.assertFalse(self.env['project.project'].search([('name', '=', task['project'])]))
