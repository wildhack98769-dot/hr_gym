"""Transient wizard for booking a client into a session."""

from odoo import fields, models


class HrGymBookingWizard(models.TransientModel):
    """Collect the client and session for a booking operation."""

    _name = 'hr.gym.booking.wizard'
    _description = 'Gym Booking Wizard'

    session_id = fields.Many2one('hr.gym.class.session', required=True)
    client_id = fields.Many2one('hr.gym.client', required=True)
    note = fields.Char()

    def action_book(self):
        """Create the booking and return it in form view."""
        self.ensure_one()
        booking = self.env['hr.gym.booking'].create(
            {
                'session_id': self.session_id.id,
                'client_id': self.client_id.id,
            }
        )
        booking.action_confirm()
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'hr.gym.booking',
            'view_mode': 'form',
            'res_id': booking.id,
            'target': 'current',
        }
