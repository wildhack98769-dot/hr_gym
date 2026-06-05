"""Gym-related extensions for the standard product template model."""

from odoo import fields, models


class ProductTemplate(models.Model):
    """Extend products so gym services can reuse the standard catalog."""

    _inherit = 'product.template'

    gym_is_service = fields.Boolean(string='Gym Service')
    gym_class_type_id = fields.Many2one('hr.gym.class.type', string='Gym Class Type')
    gym_price_factor = fields.Float(string='Gym Price Factor', default=1.0)
