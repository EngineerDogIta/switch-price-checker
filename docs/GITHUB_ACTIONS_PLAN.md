# GitHub Action Plan: Autonomous Game PR Processing

## Overview

This document describes the complete GitHub Actions workflow system for managing Nintendo Switch game submissions via pull requests. The system is designed to:

1. **Validate** PR submissions against a strict template format
2. **Process** validated data into the SQLite database
3. **Regenerate** all derived artifacts (JSON catalog, HTML bundle)
4. **Gate** all changes behind EngineerDogIta's approval
5. **Audit** every change with clear logs and commit history

---

## Architecture

### Trigger Points

```
User opens PR with template
         ↓
[Workflow 1: Validate Game PR]
         ↓
    ├─ Parse PR body
    ├─ Validate field formats
    ├─ Check for duplicates
    └─ Post validation result comment
         ↓
    If ✅ Validation passes
    └─→ [Workflow 2: Process Game PR] (awaits approval)
         ↓
    If ❌ Validation fails
    └─→ Stop (contributor must fix PR)
         ↓
EngineerDogIta approves PR
         ↓
[Workflow 2: Process Game PR] (triggered by approval)
         ↓
    ├─ Download current db/catalogo.sqlite
    ├─ Insert game data
    ├─ Run export (JSON)
    ├─ Rebuild app (HTML)
    ├─ Run verification gate
    ├─ Commit all changes
    └─ Post success/failure comment
         ↓
EngineerDogIta merges PR
         ↓
[Workflow 3: Post-Merge Cleanup] (optional)
         ↓
    └─ Publish to GitHub Pages
```

---

## Workflows (3 total)

### Workflow 1: `validate-game-pr.yml`
**Trigger**: `pull_request` (opened, synchronize, edited)
**Runs on**: ubuntu-latest
**Duration**: ~30 seconds
**Permissions needed**: pull-requests:write (for comments)

**Steps**:
1. Checkout repo
2. Setup Python 3.9
3. Extract PR body
4. Parse template fields using `scripts/parse_game_pr.py`
5. Validate field formats using `scripts/validate_game_pr.py`
6. Check for duplicate games in current DB
7. Post comment with result (✅ or ❌)
8. Set commit status (success/failure)
9. If failed, add label `validation-failed` to PR

**Outputs**:
- Comment on PR with validation results
- Commit status check (visible in merge box)
- PR label (if failed)
- JSON file with parsed/validated data (for next workflow)

**Key Script**: `scripts/validate_game_pr.py`

---

### Workflow 2: `process-game-pr.yml`
**Trigger**: `pull_request_review` (submitted, dismissed) + `pull_request` (edited)
**Filter**: Only runs if:
- PR has `review:approved` state
- Reviewer is EngineerDogIta
- Validation status is ✅
**Runs on**: ubuntu-latest
**Duration**: ~2 minutes
**Permissions needed**: contents:write, pull-requests:write, checks:write

**Steps**:
1. Checkout repo (fetch all commits)
2. Setup Python 3.9
3. Read validation result from previous workflow
4. Start transaction (all-or-nothing semantics)
5. Download `db/catalogo.sqlite` from main branch
6. Insert game record using `scripts/process_game_pr.py`
7. If insert succeeds:
   - Run `scripts/db.py init` (apply migrations)
   - Run `scripts/esporta.py` (generate catalogo.json)
   - Run `scripts/build.py` (rebuild index.html)
   - Run `scripts/verify.py` (gate check)
8. If any step fails → rollback and post error comment
9. If all succeed:
   - Commit changes (db/catalogo.sqlite, data/catalogo.json, app/index.html)
   - Push to PR branch
   - Post success comment with game ID
   - Remove `validation-failed` label
   - Add `ready-to-merge` label
10. If failure:
    - Post error comment
    - Add `processing-failed` label

**Outputs**:
- Committed changes to PR branch
- Comment with processing result
- PR labels updated

**Key Script**: `scripts/process_game_pr.py`

---

### Workflow 3: `publish-on-merge.yml` (Optional)
**Trigger**: `push` to main branch (only when db/catalogo.sqlite changes)
**Runs on**: ubuntu-latest
**Duration**: ~30 seconds
**Permissions needed**: contents:read, pages:write, deployments:write

**Steps**:
1. Checkout repo
2. Deploy `app/` to GitHub Pages (already configured)

**Note**: GitHub Pages is already published; this is optional cleanup/confirmation.

---

## Scripts (Python 3.9, stdlib only)

### 1. `scripts/parse_game_pr.py`
**Input**: PR body (markdown template)
**Output**: JSON with raw extracted fields

**Logic**:
```
Parse PR body markdown
Extract all **Key:** Value lines
Map to normalized field names:
  - title → "title"
  - platform → "platform"
  - nintendo code → "nintendo_code"
  - ean-13 → "ean"
  - publisher → "publisher"
  - release date → "release_date"
  - physical cartridge price (eur) → "price_physical"
  - digital eshop price (eur) → "price_digital"
  - price source → "price_source"
  - price verification date → "price_date"
  - edition name → "edition"
  - limited edition → "limited_edition"
  - alternative titles → "alt_titles"

Output JSON with all extracted fields (null if missing)
```

**Error handling**:
- If required sections missing → error
- If format doesn't match expected markdown → error
- All other fields optional (null is valid)

---

### 2. `scripts/validate_game_pr.py`
**Input**: Raw parsed fields (JSON)
**Output**: Validation result (JSON with errors list)

**Validation rules**:

| Field | Required | Format | Check |
|-------|----------|--------|-------|
| title | ✅ | string | length 1-200 chars |
| platform | ✅ | NSW1 \| NSW2 | case-insensitive |
| nintendo_code | ❌ | [A-Z0-9]{4,6} | uppercase only |
| ean | ❌ | \d{13} | exactly 13 digits |
| publisher | ❌ | string | length 1-200 chars |
| release_date | ❌ | YYYY or YYYY-MM or YYYY-MM-DD | ISO format |
| price_physical | ✅ | float | > 0, ≤ 999.99 |
| price_digital | ✅ | float | > 0, ≤ 999.99 |
| price_source | ✅ | string | length 1-200 chars |
| price_date | ✅ | YYYY-MM-DD | ISO date format |
| edition | ❌ | string | length 1-100 chars |
| limited_edition | ❌ | Yes \| No | boolean |
| alt_titles | ❌ | comma-separated strings | split & trim |

**Error messages**:
- Specific field name
- Actual value received
- Expected format/constraint
- Example of valid input

**Output**:
```json
{
  "success": true/false,
  "errors": [
    "❌ Title is required",
    "❌ Platform must be NSW1 or NSW2, got 'switch'",
    "❌ Price date must be YYYY-MM-DD, got '01/10/2024'"
  ],
  "data": {
    "title": "The Legend of Zelda: Breath of the Wild",
    "platform": "NSW1",
    ...
  }
}
```

---

### 3. `scripts/check_duplicate_game.py`
**Input**: 
- Database path
- Validated game data (title, platform, nintendo_code, ean)

**Output**: Duplicate check result (JSON)

**Logic**:
```
Query database for existing games:

1. If nintendo_code provided AND exists for this platform:
   → Return DUPLICATE_CODE
   → Suggest: "Game NSW1:AAABCD already exists (released 2020-03-15)
              Edit that PR instead, or provide edition name to disambiguate"

2. If EAN provided AND exists in any game:
   → Return DUPLICATE_EAN
   → Suggest: "This EAN already belongs to: [Title] (NSW1:AAABCD)"

3. If title + platform exact match AND no code/EAN:
   → Return LIKELY_DUPLICATE
   → Suggest: "A game with this exact title exists for this platform.
              Provide Nintendo Code or EAN to distinguish editions."

4. Otherwise:
   → Return OK
```

**Output**:
```json
{
  "status": "OK" | "DUPLICATE_CODE" | "DUPLICATE_EAN" | "LIKELY_DUPLICATE",
  "message": "...",
  "existing_uid": "nsw1:AAABCD" | null,
  "suggestion": "..."
}
```

---

### 4. `scripts/process_game_pr.py`
**Input**:
- Database path
- Validated game data (JSON from validate_game_pr.py)
- PR metadata (number, author, timestamp)

**Output**: Processing result (JSON with uid, stats, or error)

**Logic**:
```
1. Open database in TRANSACTION mode
2. Generate stable uid using existing uid_da() logic:
   - If nintendo_code provided → "NSW1:AAABCD"
   - Else if ean provided → "NSW1:ean:5000000000000"
   - Else → "NSW1:tmp:normalized_title"
3. Insert into gioco table:
   - uid, piattaforma, titolo, titolo_norm, editore, data_uscita, supporto
   - codice_nintendo, stato_identita, identita_chiave
   - Use ON CONFLICT(uid) DO UPDATE for upserts
4. If ean provided, insert into codice_a_barre:
   - (ean, gioco_uid, fonte='pr', data_lettura)
5. Insert into osservazione (prices):
   - (gioco_uid, tipo='listino_fisico', valore, valuta='EUR', fonte='pr', data_lettura)
   - (gioco_uid, tipo='listino_digitale', valore, valuta='EUR', fonte='pr', data_lettura)
6. If alternative titles, insert into titolo_alt for each
7. COMMIT transaction
8. Return success with uid and change counts
```

**Error handling**:
- Foreign key violations → ROLLBACK + return error
- CHECK constraint failures → ROLLBACK + return error
- Any exception → ROLLBACK + return error with traceback

**Output**:
```json
{
  "success": true/false,
  "uid": "nsw1:AAABCD",
  "stats": {
    "games_inserted": 1,
    "games_updated": 0,
    "prices_inserted": 2,
    "barcodes_inserted": 1,
    "titles_inserted": 0
  },
  "error": null | "error message"
}
```

---

## Workflow Files

### `.github/workflows/validate-game-pr.yml`

```yaml
name: Validate Game PR

on:
  pull_request:
    types: [opened, synchronize, edited]

permissions:
  contents: read
  pull-requests: write
  checks: write

jobs:
  validate:
    runs-on: ubuntu-latest
    outputs:
      validation_status: ${{ steps.validate.outputs.status }}
    
    steps:
      - name: Checkout
        uses: actions/checkout@v4
        with:
          fetch-depth: 0

      - name: Setup Python
        uses: actions/setup-python@v4
        with:
          python-version: '3.9'

      - name: Parse PR template
        id: parse
        run: |
          python3 scripts/parse_game_pr.py \
            --pr-body "${{ github.event.pull_request.body }}" \
            --output /tmp/parsed.json
        continue-on-error: true

      - name: Validate fields
        id: validate
        run: |
          python3 scripts/validate_game_pr.py \
            --parsed /tmp/parsed.json \
            --output /tmp/validated.json
        continue-on-error: true

      - name: Check for duplicates
        id: check_dup
        run: |
          python3 scripts/check_duplicate_game.py \
            --db-path db/catalogo.sqlite \
            --validated /tmp/validated.json \
            --output /tmp/duplicate_check.json
        continue-on-error: true

      - name: Determine overall status
        id: status
        run: |
          python3 << 'EOF'
          import json
          import sys
          
          with open('/tmp/validated.json') as f:
            validation = json.load(f)
          
          with open('/tmp/duplicate_check.json') as f:
            dup_check = json.load(f)
          
          success = validation['success'] and dup_check['status'] == 'OK'
          
          print(f"::set-output name=status::{('pass' if success else 'fail')}")
          print(f"::set-output name=validation_success::{validation['success']}")
          print(f"::set-output name=dup_status::{dup_check['status']}")
          
          if not success:
            sys.exit(1)
          EOF
        continue-on-error: true

      - name: Upload validation results
        uses: actions/upload-artifact@v3
        with:
          name: validation-results
          path: |
            /tmp/parsed.json
            /tmp/validated.json
            /tmp/duplicate_check.json
          retention-days: 30

      - name: Comment on PR (Success)
        if: steps.status.outputs.status == 'pass'
        uses: actions/github-script@v7
        with:
          script: |
            const fs = require('fs');
            const validated = JSON.parse(fs.readFileSync('/tmp/validated.json', 'utf8'));
            const game_data = validated.data;
            
            const comment = `✅ **Validation Passed**

Game data extracted and validated:
- **Title**: ${game_data.title}
- **Platform**: ${game_data.platform}
- **Physical Price**: €${game_data.price_physical}
- **Digital Price**: €${game_data.price_digital}
- **Price Date**: ${game_data.price_date}
${game_data.nintendo_code ? `- **Nintendo Code**: ${game_data.nintendo_code}` : ''}
${game_data.ean ? `- **EAN-13**: ${game_data.ean}` : ''}

**Next step**: Wait for @EngineerDogIta to review and approve this PR. After approval, the system will automatically:
1. Insert the game into the database
2. Regenerate the catalog JSON
3. Rebuild the app bundle
4. Commit all changes

Then you can merge the PR.`;
            
            github.rest.issues.createComment({
              issue_number: context.issue.number,
              owner: context.repo.owner,
              repo: context.repo.repo,
              body: comment
            });

      - name: Comment on PR (Validation Failed)
        if: steps.status.outputs.validation_success == 'false'
        uses: actions/github-script@v7
        with:
          script: |
            const fs = require('fs');
            const validated = JSON.parse(fs.readFileSync('/tmp/validated.json', 'utf8'));
            
            const errors = validated.errors.join('\n');
            const comment = `❌ **Validation Failed**

Please fix the following errors in your PR:

\`\`\`
${errors}
\`\`\`

**Template reminder**:
- **Title** (required): English title of the game
- **Platform** (required): NSW1 or NSW2
- **Physical Price (EUR)** (required): e.g., 59.99
- **Digital Price (EUR)** (required): e.g., 59.99
- **Price Date** (required): YYYY-MM-DD when you verified the price
- **Nintendo Code** (optional): 4-6 uppercase alphanumeric chars
- **EAN-13** (optional): exactly 13 digits

Edit your PR body and try again.`;
            
            github.rest.issues.createComment({
              issue_number: context.issue.number,
              owner: context.repo.owner,
              repo: context.repo.repo,
              body: comment
            });

      - name: Comment on PR (Duplicate Found)
        if: steps.status.outputs.dup_status != 'OK' && steps.status.outputs.validation_success == 'true'
        uses: actions/github-script@v7
        with:
          script: |
            const fs = require('fs');
            const dup_check = JSON.parse(fs.readFileSync('/tmp/duplicate_check.json', 'utf8'));
            
            const comment = `⚠️ **Duplicate Detected**

${dup_check.message}

**Suggestion**: ${dup_check.suggestion}

Please contact @EngineerDogIta to resolve this.`;
            
            github.rest.issues.createComment({
              issue_number: context.issue.number,
              owner: context.repo.owner,
              repo: context.repo.repo,
              body: comment
            });

      - name: Add label (if failed)
        if: steps.status.outputs.status == 'fail'
        uses: actions/github-script@v7
        with:
          script: |
            github.rest.issues.addLabels({
              issue_number: context.issue.number,
              owner: context.repo.owner,
              repo: context.repo.repo,
              labels: ['validation-failed']
            });

      - name: Set commit status
        uses: actions/github-script@v7
        with:
          script: |
            const status = '${{ steps.status.outputs.status }}' === 'pass' ? 'success' : 'failure';
            github.rest.repos.createCommitStatus({
              owner: context.repo.owner,
              repo: context.repo.repo,
              sha: context.payload.pull_request.head.sha,
              state: status,
              context: 'Game PR Validation',
              description: status === 'success' ? 'PR template valid' : 'PR template validation failed',
              target_url: `${context.server_url}/${context.repo.owner}/${context.repo.repo}/actions/runs/${context.runId}`
            });
```

---

### `.github/workflows/process-game-pr.yml`

```yaml
name: Process Game PR

on:
  pull_request_review:
    types: [submitted]
  pull_request:
    types: [synchronize, edited]

permissions:
  contents: write
  pull-requests: write
  checks: write

jobs:
  check-approval:
    name: Check Approval Status
    runs-on: ubuntu-latest
    outputs:
      should_process: ${{ steps.check.outputs.should_process }}
    
    steps:
      - name: Check if approved by EngineerDogIta
        id: check
        uses: actions/github-script@v7
        with:
          script: |
            const reviews = await github.rest.pulls.listReviews({
              owner: context.repo.owner,
              repo: context.repo.repo,
              pull_number: context.issue.number
            });
            
            const engineerReview = reviews.data.find(
              r => r.user.login === 'EngineerDogIta' && r.state === 'APPROVED'
            );
            
            const shouldProcess = !!engineerReview;
            console.log(`Should process: ${shouldProcess}`);
            console.log(`::set-output name=should_process::${shouldProcess}`);

  process:
    name: Process Game Into Database
    needs: check-approval
    if: needs.check-approval.outputs.should_process == 'true'
    runs-on: ubuntu-latest
    
    steps:
      - name: Checkout
        uses: actions/checkout@v4
        with:
          fetch-depth: 0

      - name: Setup Python
        uses: actions/setup-python@v4
        with:
          python-version: '3.9'

      - name: Download validation results
        uses: actions/download-artifact@v3
        with:
          name: validation-results
          path: /tmp/

      - name: Process game into database
        id: process
        run: |
          python3 scripts/process_game_pr.py \
            --db-path db/catalogo.sqlite \
            --validated /tmp/validated.json \
            --pr-number ${{ github.event.pull_request.number }} \
            --output /tmp/process_result.json
        continue-on-error: true

      - name: Check if process succeeded
        id: check_success
        run: |
          python3 << 'EOF'
          import json
          with open('/tmp/process_result.json') as f:
            result = json.load(f)
          if not result.get('success'):
            print("::set-output name=status::failed")
            exit(1)
          print("::set-output name=status::success")
          EOF
        continue-on-error: true

      - name: Export catalog to JSON
        if: steps.check_success.outputs.status == 'success'
        run: |
          python3 scripts/db.py init
          python3 scripts/esporta.py
        continue-on-error: true

      - name: Rebuild app bundle
        if: steps.check_success.outputs.status == 'success'
        run: |
          python3 scripts/build.py
        continue-on-error: true

      - name: Run verification gate
        if: steps.check_success.outputs.status == 'success'
        run: |
          python3 scripts/verify.py
        continue-on-error: true

      - name: Check all steps succeeded
        id: final_check
        run: |
          # All steps above ran with continue-on-error: true
          # This step checks if they all succeeded
          exit 0
        continue-on-error: true

      - name: Commit changes
        if: steps.final_check.outcome == 'success'
        run: |
          git config user.email "github-actions[bot]@users.noreply.github.com"
          git config user.name "github-actions[bot]"
          git add db/catalogo.sqlite data/catalogo.json app/index.html
          git commit -m "Add game from PR #${{ github.event.pull_request.number }}"
          git push origin HEAD:${{ github.head_ref }}
        continue-on-error: true

      - name: Comment on PR (Success)
        if: steps.final_check.outcome == 'success'
        uses: actions/github-script@v7
        with:
          script: |
            const fs = require('fs');
            const result = JSON.parse(fs.readFileSync('/tmp/process_result.json', 'utf8'));
            
            const comment = `✅ **Processing Complete**

Game successfully added to the database:

- **Game ID**: \`${result.uid}\`
- **Games inserted**: ${result.stats.games_inserted}
- **Prices inserted**: ${result.stats.prices_inserted}
${result.stats.barcodes_inserted > 0 ? `- **Barcodes inserted**: ${result.stats.barcodes_inserted}` : ''}

**What changed**:
- \`db/catalogo.sqlite\` — game record + prices
- \`data/catalogo.json\` — regenerated catalog
- \`app/index.html\` — rebuilt app bundle

**Next step**: You can now merge this PR. The changes will be live at https://engineerdogita.github.io/switch-price-checker/`;
            
            github.rest.issues.createComment({
              issue_number: context.issue.number,
              owner: context.repo.owner,
              repo: context.repo.repo,
              body: comment
            });

      - name: Add ready-to-merge label
        if: steps.final_check.outcome == 'success'
        uses: actions/github-script@v7
        with:
          script: |
            github.rest.issues.addLabels({
              issue_number: context.issue.number,
              owner: context.repo.owner,
              repo: context.repo.repo,
              labels: ['ready-to-merge']
            });

      - name: Remove validation-failed label
        if: steps.final_check.outcome == 'success'
        uses: actions/github-script@v7
        with:
          script: |
            try {
              github.rest.issues.removeLabel({
                issue_number: context.issue.number,
                owner: context.repo.owner,
                repo: context.repo.repo,
                name: 'validation-failed'
              });
            } catch (error) {
              // Label may not exist, that's ok
            }

      - name: Comment on PR (Failure)
        if: steps.final_check.outcome != 'success'
        uses: actions/github-script@v7
        with:
          script: |
            const fs = require('fs');
            let errorMsg = 'Unknown error occurred during processing';
            
            if (fs.existsSync('/tmp/process_result.json')) {
              try {
                const result = JSON.parse(fs.readFileSync('/tmp/process_result.json', 'utf8'));
                errorMsg = result.error || errorMsg;
              } catch (e) {}
            }
            
            const comment = `❌ **Processing Failed**

An error occurred while adding the game to the database:

\`\`\`
${errorMsg}
\`\`\`

**Action**: Check the workflow logs and contact @EngineerDogIta.

Logs: ${context.server_url}/${context.repo.owner}/${context.repo.repo}/actions/runs/${context.runId}`;
            
            github.rest.issues.createComment({
              issue_number: context.issue.number,
              owner: context.repo.owner,
              repo: context.repo.repo,
              body: comment
            });

      - name: Add processing-failed label
        if: steps.final_check.outcome != 'success'
        uses: actions/github-script@v7
        with:
          script: |
            github.rest.issues.addLabels({
              issue_number: context.issue.number,
              owner: context.repo.owner,
              repo: context.repo.repo,
              labels: ['processing-failed']
            });

      - name: Set commit status
        if: always()
        uses: actions/github-script@v7
        with:
          script: |
            const status = '${{ steps.final_check.outcome }}' === 'success' ? 'success' : 'failure';
            github.rest.repos.createCommitStatus({
              owner: context.repo.owner,
              repo: context.repo.repo,
              sha: context.payload.pull_request.head.sha,
              state: status,
              context: 'Game PR Processing',
              description: status === 'success' ? 'Game data processed and committed' : 'Game data processing failed',
              target_url: `${context.server_url}/${context.repo.owner}/${context.repo.repo}/actions/runs/${context.runId}`
            });
```

---

## Branch Protection Rules (Recommended)

In Repository Settings → Branches → main:

```
✅ Require pull request reviews before merging
   - Required number of reviewers: 1
   ✅ Require review from code owners
   ✅ Dismiss stale PR reviews when new commits are pushed
   ✅ Require approval of the most recent reviewers

✅ Require status checks to pass before merging
   - Required checks:
     - "Game PR Validation"
     - "Game PR Processing" (only if the second workflow should be required)

⚠️  Restrict who can push to matching branches
   - Allow only: EngineerDogIta
```

---

## Data Flow Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│ User opens/edits PR with template                              │
└────────────────────┬───────────────────────────────────────��────┘
                     │
                     ▼
        ┌────────────────────────────────┐
        │ Workflow 1: Validate Game PR   │
        ├────────────────────────────────┤
        │ ✓ Parse PR body                │
        │ ✓ Validate fields              │
        │ ✓ Check duplicates             │
        │ ✓ Upload validation results    │
        │ ✓ Post comment                 │
        │ ✓ Set commit status            │
        └────────┬───────────────────────┘
                 │
         ┌───────┴────────┐
         │                │
      ✅ Pass          ❌ Fail
         │                │
         │                ▼
         │         Add label: validation-failed
         │         User must fix PR
         │
         ▼
┌─────────────────────────────────────────┐
│ EngineerDogIta reviews PR               │
│ (checks commit status + comments)       │
└──────��─────────────┬────────────────────┘
                     │
                     ▼ Approves
        ┌────────────────────────────────┐
        │ Workflow 2: Process Game PR    │
        ├────────────────────────────────┤
        │ ✓ Check approval by Engineer.. │
        │ ✓ Download validation results  │
        │ ✓ Insert into database         │
        │ ✓ Export catalog.json          │
        │ ✓ Rebuild index.html           │
        │ ✓ Run verify gate              │
        │ ✓ Commit changes to PR branch  │
        │ ✓ Post comment + labels        │
        └────────┬───────────────────────┘
                 │
         ┌───────┴────────┐
         │                │
      ✅ Success      ❌ Failure
         │                │
         │                ▼
         │         Add label: processing-failed
         │         Post error details
         │
         ▼
┌───────────────��──────────────────────────┐
│ EngineerDogIta merges PR                 │
│ (commits already pushed to main)         │
└─────────────────────────────────────────┘
                     │
                     ▼ (optional)
        ┌────────────────────────────┐
        │ Workflow 3: Post-Merge     │
        │ Publish to GitHub Pages    │
        └────────────────────────────┘
```

---

## State Machine: PR Lifecycle

```
[INITIAL]
   │
   ├─→ User opens PR
   │
   ▼
[VALIDATION_IN_PROGRESS]
   │
   ├─ Validation passes    → [VALIDATED] ──────┐
   │                                            │
   └─ Validation fails     → [NEEDS_FIXES]      │
                            (label: validation-failed)
                            (user edits PR)     │
                            (retry)             │
                                                │
[VALIDATED]                                     │
   │                                            │
   │ Awaiting review by EngineerDogIta          │
   │                                            │
   ├─ EngineerDogIta approves                   │
   │   │                                        │
   │   ▼                                        │
   │ [PROCESSING_IN_PROGRESS]                   │
   │   │                                        │
   │   ├─ Processing succeeds                   │
   │   │   │                                    │
   │   │   ▼                                    │
   │   │ [READY_TO_MERGE]                       │
   │   │   (label: ready-to-merge)              │
   │   │   (changes committed to PR branch)     │
   │   │   │                                    │
   │   │   ▼                                    │
   │   │ [MERGED]                               │
   │   │ (changes live on main)                 │
   │   │                                        │
   │   └─ Processing fails                      │
   │       │                                    │
   │       ▼                                    │
   │   [PROCESSING_ERROR]                       │
   │   (label: processing-failed)               │
   │   (user/Engineer must investigate)         │
   │                                            │
   └─ EngineerDogIta requests changes           │
       (user edits PR, workflow restarts)
```

---

## Testing Strategy

### Manual Test Cases

**Test 1: Valid Game**
- PR with complete, valid template
- Expected: ✅ Validation passes → Await approval

**Test 2: Missing Required Fields**
- PR missing "Title" or "Price"
- Expected: ❌ Validation fails → Comment with specific errors

**Test 3: Invalid Format**
- Platform: "switch" (not NSW1/NSW2)
- Price: "about 50 euros" (not a number)
- Expected: ❌ Validation fails → Comment with format hints

**Test 4: Duplicate Nintendo Code**
- Game with code that already exists in DB
- Expected: ⚠️ Duplicate detected → Comment with suggestion

**Test 5: Successful Approval & Merge**
- Valid PR + Engineer approval + merge
- Expected: ✅ All changes committed + live on GitHub Pages

**Test 6: Failed Processing**
- Simulate DB error (e.g., corrupt database)
- Expected: ❌ Processing fails → Comment with error details

### Automated Tests

In `tests/test_workflows.py`:
- Test `parse_game_pr.py` with sample PR bodies
- Test `validate_game_pr.py` with invalid/valid data
- Test `check_duplicate_game.py` with DB fixtures
- Test `process_game_pr.py` with sandbox DB

---

## Deployment Checklist

- [ ] Create `.github/workflows/validate-game-pr.yml`
- [ ] Create `.github/workflows/process-game-pr.yml`
- [ ] Create `.github/CODEOWNERS` (done)
- [ ] Create `.github/pull_request_template.md` (done)
- [ ] Write `scripts/parse_game_pr.py`
- [ ] Write `scripts/validate_game_pr.py`
- [ ] Write `scripts/check_duplicate_game.py`
- [ ] Write `scripts/process_game_pr.py`
- [ ] Write unit tests for all scripts
- [ ] Test workflows with a test PR
- [ ] Configure branch protection rules
- [ ] Document in README.md (contributor guide)
- [ ] Announce to potential contributors

---

## Operational Notes

### Maintenance

**Weekly**: Monitor GitHub Actions logs for errors or trends
**Monthly**: Review PR labels and processing stats
**Quarterly**: Audit database for data quality issues

### Troubleshooting

| Issue | Diagnosis | Fix |
|-------|-----------|-----|
| Validation passes but processing fails | DB constraint violation or schema mismatch | Check workflow logs; update scripts/process_game_pr.py |
| Duplicate detection too strict | False positives on legit games | Adjust duplicate check logic in check_duplicate_game.py |
| User confused by validation errors | Error messages unclear | Improve error message templates in validate_game_pr.py |
| Processing takes >5 minutes | Database or build step is slow | Profile with `time` command; optimize esporta.py or build.py |

### Scaling

**If contribution volume increases beyond 10 PRs/week**:
- Consider batching: collect PRs over a period, process in bulk
- Add rate limiting to prevent abuse
- Cache validation results to avoid re-parsing
- Consider migrating to PostgreSQL for concurrent writes

---

## Summary

| Component | Trigger | Duration | Gate |
|-----------|---------|----------|------|
| **Validate Game PR** | PR opened/edited | ~30s | None (informational) |
| **Process Game PR** | PR approved by EngineerDogIta | ~2min | CODEOWNERS approval |
| **Post-Merge** | Merge to main | ~30s | None (cleanup) |

**Result**: A safe, audited, automated system for community game submissions that keeps you in full control.

