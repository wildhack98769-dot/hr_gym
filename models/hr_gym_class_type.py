"""Gym class type model."""

from odoo import fields, models


class HrGymClassType(models.Model):
    """Define a class category and its base pricing."""

    _name = 'hr.gym.class.type'
    _description = 'Gym Class Type'
    _order = 'parent_path, name'
    _parent_name = 'parent_id'
    _parent_store = True

    name = fields.Char(required=True, translate=True)
    parent_id = fields.Many2one('hr.gym.class.type', string='Parent Type', ondelete='cascade')
    parent_path = fields.Char(index=True)
    mode = fields.Selection(
        [('group', 'Group'), ('individual', 'Individual')],
        required=True,
        default='group',
    )
    base_price = fields.Float(string='Base Price', required=True, default=0.0)
    default_duration = fields.Float(string='Default Duration (Hours)', default=1.0)
    active = fields.Boolean(default=True)
    description = fields.Text()
    hall_ids = fields.Many2many('hr.gym.hall', string='Allowed Halls')
    session_ids = fields.One2many('hr.gym.class.session', 'class_type_id', string='Sessions')
