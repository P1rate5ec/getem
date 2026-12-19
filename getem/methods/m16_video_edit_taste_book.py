"""Method #16: Give your AI video editor a 'taste book'

Originally generated for angus-methods v2 (generator kept in docs/reference/tools_gen)
(video Nov 13, 2026: https://www.instagram.com/reel/Dfr-53Pt5Bm/). This module is now the source of truth.
"""
from __future__ import annotations

from ..core.base import Tool
from ..core.spec import ComplianceRule, InputField, Source, Step, ToolSpec


class VideoEditTasteBookTool(Tool):
    spec = ToolSpec(
        slug='video-edit-taste-book',
        title="Give your AI video editor a 'taste book'",
        method='Break down reference videos into a style guide, have AI edit in Premiere using it',
        summary=("Feed AI videos you like so it records every cut, B-roll and zoom in a 'taste book', then have it "
 'edit in Premiere Pro in that style. Optionally use a small model to keep, cut or move each line. '
 'Render many versions.'),
        inputs=(
            InputField('reference_videos', type='list', description='Videos whose editing you admire: [{url, notes, cut_rate_per_min, caption_style, music}].', role='corpus'),
            InputField('your_footage', type='str', description='What you are editing (type, length).', required=False, default=''),
            InputField('editor', type='str', description='Your editing software.', required=False, default='Premiere Pro'),
        ),
        steps=(
            Step(
                'refs',
                kind='gather',
                description='Collect breakdowns of reference edits.',
                from_input='reference_videos',
                source_hint='Your own shot-by-shot notes on each reference'),
            Step(
                'taste_book',
                kind='llm',
                description="Write a style guide (the 'taste book').",
                prompt=('References: {{refs}}\n'
             'Write a taste book: pacing (cuts per minute), hook structure, b-roll rules, captions, sound '
             'design, colour, what to never do. Each rule cites the reference(s) it came from.')),
            Step(
                'edit_instructions',
                kind='llm',
                description='Turn the taste book into editor instructions.',
                prompt=('Taste book: {{taste_book}}\n'
             'Footage: {{your_footage}}; editor: {{editor}}\n'
             'Write step-by-step edit instructions an assistant or automation could follow (markers, cut list '
             'rules, caption presets). Note what still needs a human taste check.')),
        ),
        verdict='Useful with caveats',
        verdict_why='Realistic, but the setup is harder than it looks.',
        readability=3,
        research=('By late 2026 Premiere has an agentic AI Assistant, and editors connect Claude and other '
 'assistants through plugins and MCP connectors. Reviews say AI is good at rough cuts and '
 'transcript edits but still weak on judgement.'),
        critique=("Using reference edits as a style guide is a good idea and matches how human editors learn. He's "
 "candid that AI can't replace taste. The setup is more technical than he suggests."),
        caveats=(
            'Using reference edits as a style guide matches how human editors learn.',
            'AI cannot replace taste (he says so too).',
            'The setup (AI driving Premiere) is more technical than shown.',
        ),
        risk_level='low',
        warnings=(),
        compliance=(),
        excluded_features=(),
        sources=(
            Source('Premiere AI Assistant FAQ', 'https://helpx.adobe.com/premiere/desktop/premiere-ai-assistant/assistant-faq.html', 'helpx.adobe.com'),
            Source('Agentic video editing in 2026: what AI can do', 'https://grain.photo/blog/agentic-video-editing', 'grain.photo'),
        ),
        video_url='https://www.instagram.com/reel/Dfr-53Pt5Bm/',
        video_date='Nov 13, 2026',
        tags=('video', 'editing', 'ai'),
        sota=('Agents that cut by transcript, remove silences, add B-roll and zooms in Premiere via MCP; '
 'academic work on [long-video instructional editing (NeurIPS '
 '2026)](https://jalammar.github.io/neurips_2026/p/151911/). Best existing implementation: '
 '[hetpatel-11/Adobe_Premiere_Pro_MCP](https://github.com/hetpatel-11/Adobe_Premiere_Pro_MCP) '
 "(★1,041, last push 2026-11-28). Go beyond: 'Taste book' as data: scene-detect reference videos "
 '(PySceneDetect-style), compute cut-rate, zoom events, caption timing, music cues → JSON style '
 "profile the agent must hit. Auto-score each render's style distance to the profile and keep the "
 'closest.'),
    )
