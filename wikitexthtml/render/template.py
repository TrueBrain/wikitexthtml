import wikitextparser

from . import (
    nesting,
    preprocess,
    parameter,
    parser_function,
)
from ..exceptions import (
    ExpansionLimitReached,
    InvalidTemplate,
)
from ..prototype import WikiTextHtml


def _render_template(instance: WikiTextHtml, template: wikitextparser.Template):
    name = template.name.strip()

    # Also count templates that turn out not to be expanded, as handling those
    # takes time too.
    try:
        instance.charge_expansion(templates=1)
    except ExpansionLimitReached:
        return

    try:
        exists = instance.template_exists(name)
        if not exists:
            instance.add_error(f'Template "{name}" does not exist.')
    except InvalidTemplate as e:
        # Errors always end with a dot, hence the [:-1].
        instance.add_error(f'{e.args[0][:-1]} (template "{{{{{name}}}}}").')
        return

    instance._templates.add(name)
    if instance._template_path.count(name) >= 10:
        instance.add_error(
            f'Template "{name}" was transcluded itself more than ten times (recursion depth limit reached).'
        )
        return
    if len(instance._template_path) >= instance.template_depth_limit:
        instance.add_error(
            f'Template "{name}" is nested more than {instance.template_depth_limit} levels deep '
            f"(nesting depth limit reached)."
        )
        return
    instance._template_path.append(name)

    try:
        body = instance.template_load(name) if exists else instance.template_missing(name)
        if body is None:
            return

        instance.charge_expansion(size=len(body))
        body = preprocess.begin(instance, body, is_transcluding=True)
        body = preprocess.hr_line(instance, body)
        body = nesting.replace(instance, body)

        wtp = wikitextparser.parse(body)

        parameter.replace(instance, wtp, template.arguments)
        # The arguments make it nested deeper than the template itself.
        body = nesting.replace(instance, wtp.string)
        if body != wtp.string:
            wtp = wikitextparser.parse(body)
        parser_function.replace(instance, wtp)
        replace(instance, wtp)

        template.string = nesting.replace(instance, wtp.string)
    except ExpansionLimitReached:
        # Leave this template as-is; the error is already added.
        pass
    finally:
        instance._template_path.pop()


def replace(instance: WikiTextHtml, wikitext: wikitextparser.WikiText, parent: wikitextparser.WikiText = None):
    for template in reversed(wikitext.templates):
        # These snippets are meant to be replaced at the end, so hold off on
        # those for now.
        if template.name == instance._snippet_name:
            continue

        # Run the templates breadth first. This means that if there is any
        # template inside an argument (of a template), it is resolved after
        # the parent.
        if template.parent("Template") != parent:
            continue

        _render_template(instance, template)
        replace(instance, template, template)
