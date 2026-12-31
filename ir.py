from lxml import etree

from trytond.pool import Pool, PoolMeta


class _WidgetValidator:
    def __init__(self, validator):
        self._validator = validator

    def _prepare_tree(self, tree):
        # Modules can extend ir.ui.view after the validator has been cached.
        widgets = Pool().get('ir.ui.view').get_custom_widgets()
        tree = etree.fromstring(etree.tostring(tree))
        for field in tree.iter('field'):
            widget = field.get('widget')
            if (widget == 'document'
                    and field.get('inherit_theme') in {'0', '1'}):
                del field.attrib['inherit_theme']
            if widget in widgets:
                field.set('widget', 'text')
                if widget in {'block', 'code'}:
                    field.attrib.pop('language', None)
        return tree

    def _validate_tree(self, tree, method):
        validator = self._validator
        tree = self._prepare_tree(tree)
        while hasattr(validator, '_validator'):
            tree = validator._prepare_tree(tree)
            validator = validator._validator
        return getattr(validator, method)(tree)

    def validate(self, tree):
        return self._validate_tree(tree, 'validate')

    def assertValid(self, tree):
        return self._validate_tree(tree, 'assertValid')

    @property
    def error_log(self):
        validator = self._validator
        while hasattr(validator, '_validator'):
            validator = validator._validator
        return validator.error_log


class View(metaclass=PoolMeta):
    __name__ = 'ir.ui.view'

    @classmethod
    def get_custom_widgets(cls):
        """Return additional form widget names accepted by the validator."""
        return {'block', 'code'}

    @classmethod
    def _validator(cls, type_):
        validator = super()._validator(type_)
        if type_ not in {'form', 'list-form'}:
            return validator
        # Another module may have cached its own wrapper around ours.
        current = validator
        while hasattr(current, '_validator'):
            if isinstance(current, _WidgetValidator):
                return validator
            current = current._validator
        validator = _WidgetValidator(validator)
        key = (cls.__name__, type_)
        return cls._get_validator_cache.set(key, validator)
