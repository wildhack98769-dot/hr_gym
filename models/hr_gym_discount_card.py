"""Gym discount card model."""

from odoo import api, fields, models
from odoo.exceptions import ValidationError


class HrGymDiscountCard(models.Model):
    """Describe discount card terms and applicability."""

    _name = 'hr.gym.discount.card'
    _description = 'Gym Discount Card'
    _order = 'name'

    name = fields.Char(required=True, translate=True)
    discount_percent = fields.Float(string='Discount %', required=True, default=0.0)
    condition_text = fields.Text(string='Conditions')
    valid_from = fields.Date()
    valid_to = fields.Date()
    active = fields.Boolean(default=True)
    class_type_ids = fields.Many2many('hr.gym.class.type', string='Applicable Class Types')

    @api.constrains('discount_percent')
    def _check_discount_percent(self):
        """Reject invalid discount percentages."""
        for card in self:
            if card.discount_percent < 0 or card.discount_percent > 100:
                raise ValidationError('Discount percent must be between 0 and 100.')

    def applies_to_class_type(self, class_type):
        """Return whether the card applies to the given class type or any of its descendants."""
        self.ensure_one()
        if not self.class_type_ids:
            return True
        if not class_type:
            return False
        applicable_types = self.env['hr.gym.class.type'].search([('id', 'child_of', self.class_type_ids.ids)])
        return class_type in applicable_types
