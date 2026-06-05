"""Test suite for the gym management module."""

from datetime import datetime, timedelta

from odoo import Command
from odoo.exceptions import ValidationError
from odoo.tests.common import TransactionCase


class TestHrGym(TransactionCase):
    """Cover the primary gym models, wizards, and integrations."""

    def setUp(self):
        """Prepare a reusable base fixture for the test cases."""
        super().setUp()
        self.company = self.env.company

        self.cash_account = self.env['account.account'].create(
            {
                'code': '900001',
                'name': 'Gym Cash Account',
                'account_type': 'asset_cash',
                'company_ids': [Command.link(self.company.id)],
            }
        )
        self.income_account = self.env['account.account'].create(
            {
                'code': '700001',
                'name': 'Gym Income Account',
                'account_type': 'income',
                'company_ids': [Command.link(self.company.id)],
            }
        )
        self.journal = self.env['account.journal'].create(
            {
                'name': 'Gym Cash Journal',
                'type': 'cash',
                'code': 'GYM',
                'default_account_id': self.cash_account.id,
            }
        )

        self.hall = self.env['hr.gym.hall'].create(
            {
                'name': 'Yoga Hall',
                'capacity': 10,
                'price_factor': 1.0,
            }
        )
        self.trainer = self.env['hr.gym.trainer'].create(
            {
                'name': 'Trainer One',
                'hourly_rate': 100.0,
                'price_factor': 1.0,
            }
        )
        self.class_type = self.env['hr.gym.class.type'].create(
            {
                'name': 'Group Training',
                'mode': 'group',
                'base_price': 200.0,
            }
        )
        self.child_class_type = self.env['hr.gym.class.type'].create(
            {
                'name': 'Group Training Advanced',
                'parent_id': self.class_type.id,
                'mode': 'group',
                'base_price': 150.0,
            }
        )
        self.card = self.env['hr.gym.discount.card'].create(
            {
                'name': 'Gold',
                'discount_percent': 20.0,
                'active': True,
                'class_type_ids': [(6, 0, [self.class_type.id])],
            }
        )
        self.client = self.env['hr.gym.client'].create(
            {
                'name': 'Client One',
                'discount_card_id': self.card.id,
            }
        )

    def _make_session(self, start_hour=10, status='planned', class_type=None, trainer=None, hall=None):
        """Create a one-hour session for reuse in tests."""
        session_class_type = class_type or self.class_type
        session_trainer = trainer or self.trainer
        session_hall = hall or self.hall
        start = datetime(2026, 1, 10, start_hour, 0, 0)
        end = start + timedelta(hours=1)
        return self.env['hr.gym.class.session'].create(
            {
                'name': 'Test Session',
                'class_type_id': session_class_type.id,
                'hall_id': session_hall.id,
                'trainer_id': session_trainer.id,
                'start_datetime': start,
                'end_datetime': end,
                'max_participants': 10,
                'status': status,
            }
        )

    def _make_booking(self, session=None, client=None):
        """Create a booking for the given session and client."""
        booking_session = session or self._make_session()
        booking_client = client or self.client
        return self.env['hr.gym.booking'].create(
            {
                'session_id': booking_session.id,
                'client_id': booking_client.id,
            }
        )

    def test_hall_model_creation(self):
        """Ensure the hall model stores the expected base fields."""
        hall = self.env['hr.gym.hall'].create(
            {
                'name': 'Cardio Hall',
                'capacity': 15,
                'price_factor': 1.1,
            }
        )
        self.assertEqual(hall.name, 'Cardio Hall')
        self.assertEqual(hall.capacity, 15)
        self.assertAlmostEqual(hall.price_factor, 1.1)

    def test_discount_card_model_validation(self):
        """Ensure the discount card model accepts valid values."""
        card = self.env['hr.gym.discount.card'].create(
            {
                'name': 'Silver',
                'discount_percent': 10.0,
                'condition_text': 'Issued after repeat visits.',
            }
        )
        self.assertEqual(card.discount_percent, 10.0)

    def test_class_type_model_creation(self):
        """Ensure the class type model stores class mode and price."""
        class_type = self.env['hr.gym.class.type'].create(
            {
                'name': 'Personal Boxing',
                'mode': 'individual',
                'base_price': 250.0,
                'default_duration': 1.5,
            }
        )
        self.assertEqual(class_type.mode, 'individual')
        self.assertAlmostEqual(class_type.default_duration, 1.5)

    def test_client_model_links_history(self):
        """Ensure the client model exposes booking and payment relations."""
        booking = self._make_booking()
        payment = self.env['hr.gym.payment'].create(
            {
                'client_id': self.client.id,
                'booking_id': booking.id,
                'journal_id': self.journal.id,
                'amount': 192.0,
                'method': 'cash',
                'state': 'draft',
            }
        )
        self.assertEqual(payment.client_id, self.client)
        self.assertIn(booking, self.client.booking_ids)
        self.assertIn(payment, self.client.payment_ids)

    def test_trainer_model_fields(self):
        """Ensure the trainer model stores workload-related fields."""
        trainer = self.env['hr.gym.trainer'].create(
            {
                'name': 'Trainer Two',
                'specialization': 'Functional',
                'hourly_rate': 130.0,
                'price_factor': 1.0,
            }
        )
        self.assertEqual(trainer.specialization, 'Functional')
        self.assertAlmostEqual(trainer.hourly_rate, 130.0)

    def test_class_session_model_computes_duration(self):
        """Ensure a class session computes its duration and price."""
        session = self._make_session()
        self.assertAlmostEqual(session.duration_hours, 1.0)
        self.assertAlmostEqual(session.base_price, 200.0)
        self.assertAlmostEqual(session.final_price, 200.0)

    def test_schedule_conflict_is_blocked(self):
        """Ensure overlapping sessions are rejected."""
        self._make_session(start_hour=10)
        with self.assertRaises(ValidationError):
            self.env['hr.gym.class.session'].create(
                {
                    'name': 'Overlap',
                    'class_type_id': self.class_type.id,
                    'hall_id': self.hall.id,
                    'trainer_id': self.trainer.id,
                    'start_datetime': datetime(2026, 1, 10, 10, 30, 0),
                    'end_datetime': datetime(2026, 1, 10, 11, 30, 0),
                    'max_participants': 10,
                }
            )

    def test_booking_model_creation(self):
        """Ensure booking creation calculates discount and final price."""
        session = self._make_session()
        booking = self._make_booking(session=session)
        self.assertEqual(booking.price_before_discount, 200.0)
        self.assertEqual(booking.discount_rate, 20.0)
        self.assertEqual(booking.final_price, 160.0)

    def test_booking_discount_applies_to_child_class_types(self):
        """Ensure a card assigned to a parent class type applies to its children."""
        session = self._make_session(class_type=self.child_class_type)
        booking = self._make_booking(session=session)
        self.assertEqual(booking.price_before_discount, 150.0)
        self.assertEqual(booking.discount_rate, 20.0)
        self.assertEqual(booking.final_price, 120.0)

    def test_booking_wizard_creates_booking(self):
        """Ensure the booking wizard creates and confirms a booking."""
        session = self._make_session()
        wizard = self.env['hr.gym.booking.wizard'].create(
            {
                'session_id': session.id,
                'client_id': self.client.id,
            }
        )
        action = wizard.action_book()
        booking = self.env['hr.gym.booking'].browse(action['res_id'])
        self.assertEqual(booking.state, 'confirmed')
        self.assertEqual(booking.session_id, session)

    def test_payment_posts_account_move(self):
        """Ensure payment posting creates a posted journal entry."""
        session = self._make_session()
        booking = self._make_booking(session=session)
        payment = self.env['hr.gym.payment'].create(
            {
                'client_id': self.client.id,
                'booking_id': booking.id,
                'journal_id': self.journal.id,
                'amount': 160.0,
                'method': 'cash',
                'state': 'draft',
            }
        )

        payment.action_post()

        self.assertEqual(payment.state, 'posted')
        self.assertTrue(payment.move_id)
        self.assertEqual(payment.move_id.state, 'posted')
        self.assertEqual(len(payment.move_id.line_ids), 2)
        self.assertAlmostEqual(sum(payment.move_id.line_ids.mapped('debit')), 160.0)
        self.assertAlmostEqual(sum(payment.move_id.line_ids.mapped('credit')), 160.0)

        with self.assertRaises(ValidationError):
            payment.action_cancel()

    def test_trainer_salary_model_and_line(self):
        """Ensure salary lines are collected and totals are computed."""
        session = self._make_session()
        booking = self._make_booking(session=session)
        booking.action_mark_attended()

        salary = self.env['hr.gym.trainer.salary'].create(
            {
                'trainer_id': self.trainer.id,
                'year': 2026,
                'month': '1',
            }
        )
        salary.action_compute_lines()

        self.assertEqual(len(salary.line_ids), 1)
        self.assertAlmostEqual(salary.work_hours, 1.0)
        self.assertAlmostEqual(salary.amount, 100.0)
        self.assertEqual(salary.line_ids.session_status, 'done')
        self.assertTrue(salary.line_ids.counted_in_salary)

    def test_salary_wizard_opens_salary(self):
        """Ensure the salary wizard opens or creates the salary record."""
        session = self._make_session(start_hour=12)
        booking = self._make_booking(session=session)
        booking.action_mark_attended()

        wizard = self.env['hr.gym.salary.wizard'].create(
            {
                'trainer_id': self.trainer.id,
                'period_date': datetime(2026, 1, 10).date(),
            }
        )
        action = wizard.action_open_salary()
        salary = self.env['hr.gym.trainer.salary'].browse(action['res_id'])
        self.assertEqual(salary.trainer_id, self.trainer)
        self.assertTrue(salary.line_ids)

    def test_partner_extension_fields(self):
        """Ensure the partner extension stores gym-specific metadata."""
        partner = self.env['res.partner'].create(
            {
                'name': 'Gym Contact',
                'gym_contact_role': 'client',
                'gym_notes': 'Linked from the gym module.',
            }
        )
        self.assertEqual(partner.gym_contact_role, 'client')
        self.assertEqual(partner.gym_notes, 'Linked from the gym module.')

    def test_product_template_extension_fields(self):
        """Ensure the product extension stores gym service metadata."""
        unit = self.env.ref('uom.product_uom_unit')
        product = self.env['product.template'].create(
            {
                'name': 'Yoga Pass',
                'detailed_type': 'service',
                'uom_id': unit.id,
                'uom_po_id': unit.id,
                'gym_is_service': True,
                'gym_price_factor': 1.5,
            }
        )
        self.assertTrue(product.gym_is_service)
        self.assertAlmostEqual(product.gym_price_factor, 1.5)

    def test_pdf_reports_are_registered(self):
        """Ensure all defined PDF reports are registered in the registry."""
        reports = [
            'hr_gym.action_report_hr_gym_session_pdf',
            'hr_gym.action_report_hr_gym_client_history_pdf',
            'hr_gym.action_report_hr_gym_trainer_history_pdf',
            'hr_gym.action_report_hr_gym_salary_pdf',
        ]
        for xmlid in reports:
            report = self.env.ref(xmlid)
            self.assertEqual(report.report_type, 'qweb-pdf')
            self.assertTrue(report.binding_model_id)
            self.assertTrue(report.report_name.startswith('hr_gym.'))
