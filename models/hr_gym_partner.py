"""Gym-related extensions for the standard partner model."""

from odoo import fields, models


class ResPartner(models.Model):
    """Extend contacts with gym-specific linkage fields."""

    _inherit = 'res.partner'

    gym_contact_role = fields.Selection(
        [
            ('client', 'Client'),
            ('trainer', 'Trainer'),
            ('other', 'Other'),
        ],
        string='Gym Contact Role',
    )
    gym_client_id = fields.Many2one('hr.gym.client', string='Linked Gym Client')
    gym_trainer_id = fields.Many2one('hr.gym.trainer', string='Linked Gym Trainer')
    gym_notes = fields.Char(string='Gym Notes')
