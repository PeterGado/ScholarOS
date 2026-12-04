"""Guides as data (Build Plan Slice 4).

A guide is a department's writing format - chapter titles and ordered per-section rules -
stored as data and versioned, not hard-coded into a prompt. Seeded with five Nigerian
formats plus the existing FELC template as a marked non-Nigerian example; importable as JSON
by the operator and previewable before anyone generates with it.

Nothing here generates prose: the rules become Writing Segments (app.modules.writing) and are
rendered by the existing context assembly, so switching a guide changes the output without a
code change or a deploy.
"""
