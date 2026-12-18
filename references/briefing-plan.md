# Briefing editorial plan

Use the full `briefing-inventory.json` as the source list. Its `articles` object is keyed by the date-prefixed changelog slug. Each value has `scope`, `labels`, `title`, publication `date`, original `url`, and `summary`. Use the exact slug keys from the inventory. The plan does not set scope or create sources.

## Editorial workflow

1. Review every row before deciding on the hierarchy. For a broad Copilot scope, cloud agents, Agent Merge, Automations, Actions, GHAS, code review, IDEs, Copilot app, CLI/SDK, models, Fusion, governance, and billing are possible subjects, not a checklist. Discover additional subjects or split, merge, or omit example buckets based on the actual material.
2. Select supplemental posts for relevance to the briefing, not merely because they matched a label. Group them where they help explain a topic. Unselected supplemental candidates stay out of the deck; it explicitly labels the supplemental selection as curated.
3. Give each primary article one home: one topic timeline entry or `appendix_only` with a reason. Keep substantially overlapping weekly roundups in the appendix, but carry any unique facts into their appropriate topic entries using `references`. A roundup can be cited by multiple entries without being assigned multiple times. Verify each claim and milestone in the source.
4. Order the entries in each topic oldest-first by earliest publication date among their assigned `sources`. Combine notices and final announcements for the same change into one timeline entry when it helps understanding; list all their sources in publication order and keep the published and effective dates separate. Distinguish preview, GA, scheduled retirement and confirmed retirement. If a date or status is unknown, explain what is known in the entry text; do not infer a launch or retirement from the publication date.
5. Write short, stand-alone entries and add a topic takeaway when it helps the audience. Add `decisions` only for material, sourced deadlines or actionable decisions, and phrase recommendations as such. Avoid repeated general updates on those slides. Localize the cover, topics, takeaways, entry text, UI strings, and status labels; the original article titles still follow the summary workflow's title rules.

## JSON shape

Example keys and values below are illustrative. Copy the locale and dates from the inventory.

```json
{
  "locale": "en",
  "from_date": "2025-01-01",
  "to_date": "2025-01-31",
  "title": "GitHub product briefing",
  "ui": {
    "agenda": "Agenda",
    "appendix": "Article appendix",
    "previous": "Back",
    "next": "Next",
    "published": "Published",
    "effective": "Effective",
    "reference": "See also",
    "primary": "Primary scope",
    "supplemental": "Related",
    "curated": "Selected related updates",
    "takeaway": "Takeaway",
    "decisions": "Deadlines and decisions"
  },
  "statuses": {
    "scheduled_retirement": "Scheduled retirement",
    "confirmed_retirement": "Confirmed retirement"
  },
  "chapters": [
    {
      "title": "Administration",
      "topics": [
        {
          "title": "Legacy integration",
          "takeaway": "Use the replacement for any new integration work.",
          "entries": [
            {
              "text": "The original cutoff was postponed; the replacement is now required.",
              "sources": ["2025-01-02-integration-notice", "2025-01-22-integration-retired"],
              "references": ["2025-01-23-weekly-roundup"],
              "milestones": [
                {"status": "scheduled_retirement", "date": "2025-01-19"},
                {"status": "confirmed_retirement", "date": "2025-01-22"}
              ]
            }
          ]
        }
      ]
    }
  ],
  "appendix_only": {
    "2025-01-23-weekly-roundup": "Overlaps the timeline; unique details are cited there."
  },
  "decisions": [
    {
      "text": "Check remaining integrations for calls to the retired endpoint.",
      "sources": ["2025-01-22-integration-retired"]
    }
  ]
}
```

`takeaway`, `references`, `milestones`, `appendix_only`, and `decisions` are optional. `sources` assigns articles to a topic; `references` cites already assigned articles without moving them. Decisions reuse sources already selected for the topic slides or appendix. Include up to four total citations per entry and at most two dated milestones, in effective date order. The status keys are `preview`, `ga`, `scheduled_retirement`, and `confirmed_retirement`; provide localized labels for any you use. For other statuses, use the entry text. Keep titles, takeaways and entries as single-line strings (limits: 72 characters for topic/chapter titles, 150 for takeaways and 210 for entries; wide characters count double). Longer topics automatically continue on more slides, without reducing font size.
