"""Method #17: Turn your saved videos into a mastery-learning course

Originally generated for angus-methods v2 (generator kept in docs/reference/tools_gen)
(video Nov 12, 2026: https://www.instagram.com/reel/DfpeHL1NMHT/). This module is now the source of truth.
"""
from __future__ import annotations

from ..core.base import Tool
from ..core.spec import ComplianceRule, InputField, Source, Step, ToolSpec


class MasteryLearningCurriculumTool(Tool):
    spec = ToolSpec(
        slug='mastery-learning-curriculum',
        title='Turn your saved videos into a mastery-learning course',
        method=('Mastery learning: cluster saved content into 2–3 skills, fill gaps, build NotebookLM quizzes, '
 "don't move on until you pass"),
        summary=('Have AI save, transcribe and group your saved social videos into skills, map the gaps, find more '
 'videos to fill them, build a curriculum, make a NotebookLM notebook for each module with '
 'quizzes, and only move on once you pass. Cites Alpha School (about US$40K a year).'),
        inputs=(
            InputField('saved_items', type='list', description='Saved posts/videos/notes: [{title, text}].', required=False, default=[], role='corpus'),
            InputField('goal', type='str', description='What you want to be able to do.'),
            InputField('hours_per_week', type='float', description='Study time available.', required=False, default=5.0),
            InputField('pass_mark_pct', type='int', description='Quiz score needed before moving on.', required=False, default=80),
        ),
        steps=(
            Step(
                'saved',
                kind='gather',
                description='Collect your saved material.',
                from_input='saved_items',
                source_hint='Your saved Instagram/TikTok/YouTube items, bookmarks, notes'),
            Step(
                'themes',
                kind='analyze',
                description='Find the most common topics.',
                analyzer='keyword_frequency',
                params={'source': 'saved', 'text_key': 'text'}),
            Step(
                'skills',
                kind='llm',
                description='Cluster into 2-3 core skills and find gaps.',
                prompt=('Goal: {{goal}}\n'
             'Saved material: {{saved}}\n'
             'Common terms: {{themes}}\n'
             'Group the material into 2-3 core skills. For each skill, list gaps the clips do not cover and '
             'suggest deeper sources to add (books, courses, documentation) by type; do not invent titles.')),
            Step(
                'curriculum',
                kind='llm',
                description='Build a mastery-learning plan with quizzes.',
                prompt=('Skills: {{skills}}\n'
             'Hours per week: {{hours_per_week}}; pass mark: {{pass_mark_pct}}%.\n'
             'Write a week-by-week plan. For each unit: objective, practice task, a 5-question quiz with '
             'answers, and the rule: do not move on until you score {{pass_mark_pct}}%. Remind the learner to '
             'check AI-generated quiz answers against the source.')),
        ),
        verdict='Useful with caveats',
        verdict_why='A sound learning principle with an overhyped example.',
        readability=4,
        research=("Mastery learning has real research behind it, but Bloom's famous '2 sigma' effect is overstated: "
 "Education Next found only one of 65 tutoring studies hit it. Alpha School's headline growth "
 'claims have been challenged. NotebookLM does make quizzes and flashcards.'),
        critique=("A useful self-study system, and his 'it's about discipline' point is right. Social clips are a "
 'shallow source, so add books or courses. Quizzes generated from your own sources still need '
 'checking.'),
        caveats=(
            "Mastery learning (Bloom) is a sound principle; his 'it's about discipline' point is right.",
            'Social clips are a shallow source; add books or courses.',
            'Quizzes generated from your own sources still need checking.',
        ),
        risk_level='low',
        warnings=(),
        compliance=(),
        excluded_features=(),
        sources=(
            Source('Two-sigma tutoring: science fiction vs fact', 'https://www.educationnext.org/two-sigma-tutoring-separating-science-fiction-from-science-fact/', 'educationnext.org'),
            Source('Why parents love a school with bogus numbers', 'https://www.theargumentmag.com/p/why-parents-love-a-school-with-bogus', 'theargumentmag.com'),
            Source('NotebookLM flashcards and quizzes', 'https://blog.google/technology/google-labs/notebooklm-app-quizzes-flashcards/', 'blog.google'),
        ),
        video_url='https://www.instagram.com/reel/DfpeHL1NMHT/',
        video_date='Nov 12, 2026',
        tags=('learning', 'education'),
        sota=('Source-grounded tutors that quiz you from your own material; adaptive paths that branch on quiz '
 'results. Best existing implementation: [NotebookLM flashcards and quizzes (Google, Nov '
 '2025)](https://blog.google/technology/google-labs/notebooklm-app-quizzes-flashcards/). Go '
 'beyond: Saved-video ingester (manual export/share-sheet) → transcribe → cluster into skills → '
 'gap-fill with books/courses, not just more clips. Mastery gate + spaced repetition (FSRS-style '
 'scheduling) with practical tasks, not only multiple choice.'),
    )
