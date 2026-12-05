# CAREERBRIDGE — AI Career Readiness & Evidence Intelligence Platform

**Verify what candidates demonstrate, not merely what they claim.**

CareerBridge helps students prepare for employment through evidence-based resume claim verification, real job requirement & skill-gap analysis grounded in official **O*NET 31.0** and **ESCO** occupational taxonomies, transcript-grounded interview coaching, transparent evaluation rubrics, and mentor-guided improvement.

---

## Core Modules

1. **Student Dashboard (`/dashboard`)**: Career goals, O*NET/ESCO-linked target roles, 8-step first-time readiness journey, claim verification metrics, active job skill gaps, interview coaching summary, and one-click PDF readiness report export.
2. **Resume & Evidence Intelligence (`/evidence`)**: Real PDF (`pdfplumber`) and DOCX (`python-docx`) upload with `[Page X, Line Y]` citations, project documentation, multimodal screenshot inspection (Nexus Vision), public GitHub repository inspection, interactive **SVG Evidence Graph**, and candidate claim correction/linking.
3. **Job Intelligence & Skill Gap Analysis (`/jobs`)**: Real job description text or employer career URL retrieval with UTC timestamps, O*NET 31.0 (`1,016` occupations) and ESCO (`35` occupations) alignment, deterministic gap mapping, and actionable project/learning suggestions.
4. **AI Interview Studio (`/interview`)**: Role- & gap-grounded question generation, text and browser-recorded audio answers transcribed via Nexus `whisper-1`, transparent 5-dimension rubric (`Structure`, `Specificity`, `Relevance`, `Individual Contribution`, `Technical Explanation`), verbatim transcript evidence verification, and attempt-over-attempt comparison.
5. **Performance & Improvement Centre (`/performance`)**: Recharts trajectory & 5-dimension radar profile, recurring weaknesses, explicit separation of deterministic observed deltas from AI coaching estimates, and structured improvement plans.
6. **Mentor Workspace (`/mentor`)**: RBAC-protected mentor dossier inspection, AI score challenging/overriding, approval workflow, 5 role-specific practice question generation, improvement plan assignment, **Nexus TTS (`polly-standard`)** spoken mentor feedback, and auditable review history.
7. **Trust, Bias & Data Transparency (`/trust`)**: Live Nexus AI capability probe, interactive counterfactual name/pronoun bias test, official dataset provenance manifest, consent withdrawal, and permanent self-service data deletion.

---

## Documentation Index

- [System Architecture](docs/ARCHITECTURE.md)
- [Real Dataset Provenance Report](docs/REAL_DATASET_PROVENANCE_REPORT.md)
- [Nexus AI Integration Guide](docs/NEXUS_INTEGRATION_GUIDE.md)
- [Setup & Deployment Guide](docs/SETUP_AND_DEPLOYMENT_GUIDE.md)
- [Known Limitations & Next Steps](docs/LIMITATIONS_AND_NEXT_STEPS.md)
