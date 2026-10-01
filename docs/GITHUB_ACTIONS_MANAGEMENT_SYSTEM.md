# Database Trash System & Entry Management

## Overview

This document extends the GitHub Actions plan to support:
1. **Soft-delete (trash bin)** — mark entries as deleted without removing data
2. **Edit operations** — update existing game entries
3. **Restore operations** — recover deleted entries
4. **Audit trail** — track all changes with timestamps and authors

---

## Part 1: Soft-Delete System (Trash Bin)

### Schema Changes

Add a new table to track deletions:

```sql
CREATE TABLE gioco_trash (
  uid               TEXT PRIMARY KEY,
  piattaforma       TEXT NOT NULL,
  titolo            TEXT NOT NULL,
  data_uscita       TEXT,
  codice_nintendo   TEXT,
  ean_primario      TEXT,
  stato             TEXT NOT NULL DEFAULT 'trashed'
                    CHECK (stato IN ('active','trashed','archived')),
  eliminato_da      TEXT NOT NULL,
  eliminato_il      TEXT NOT NULL DEFAULT (datetime('now')),
  motivo            TEXT,
  può_ripristinare  INTEGER NOT NULL DEFAULT 1 CHECK (può_ripristinare IN (0,1)),
  data_ripristino   TEXT,
  ripristinato_da   TEXT,
  extra_json        TEXT,
  FOREIGN KEY (uid) REFERENCES gioco(uid) ON DELETE CASCADE
);

-- Track modification history
CREATE TABLE gioco_audit (
  audit_id       INTEGER PRIMARY KEY,
  uid            TEXT NOT NULL REFERENCES gioco(uid) ON DELETE CASCADE,
  operazione     TEXT NOT NULL CHECK (operazione IN ('create','update','delete','restore')),
  modificato_da  TEXT NOT NULL,
  modificato_il  TEXT NOT NULL DEFAULT (datetime('now')),
  campo          TEXT,
  valore_vecchio TEXT,
  valore_nuovo   TEXT,
  pr_numero      INTEGER,
  commit_sha     TEXT,
  note           TEXT
);
```

### Migration File

Create `db/migrazioni/0004_trash_system.sql`:

```sql
-- Add soft-delete support
PRAGMA foreign_keys = ON;

-- Trash bin table
CREATE TABLE gioco_trash (
  uid               TEXT PRIMARY KEY,
  piattaforma       TEXT NOT NULL,
  titolo            TEXT NOT NULL,
  data_uscita       TEXT,
  codice_nintendo   TEXT,
  ean_primario      TEXT,
  stato             TEXT NOT NULL DEFAULT 'trashed'
                    CHECK (stato IN ('active','trashed','archived')),
  eliminato_da      TEXT NOT NULL,
  eliminato_il      TEXT NOT NULL DEFAULT (datetime('now')),
  motivo            TEXT,
  può_ripristinare  INTEGER NOT NULL DEFAULT 1 CHECK (può_ripristinare IN (0,1)),
  data_ripristino   TEXT,
  ripristinato_da   TEXT,
  extra_json        TEXT,
  FOREIGN KEY (uid) REFERENCES gioco(uid) ON DELETE CASCADE
);

-- Audit log
CREATE TABLE gioco_audit (
  audit_id       INTEGER PRIMARY KEY,
  uid            TEXT NOT NULL REFERENCES gioco(uid) ON DELETE CASCADE,
  operazione     TEXT NOT NULL CHECK (operazione IN ('create','update','delete','restore')),
  modificato_da  TEXT NOT NULL,
  modificato_il  TEXT NOT NULL DEFAULT (datetime('now')),
  campo          TEXT,
  valore_vecchio TEXT,
  valore_nuovo   TEXT,
  pr_numero      INTEGER,
  commit_sha     TEXT,
  note           TEXT
);

CREATE INDEX ix_gioco_audit_uid ON gioco_audit(uid, modificato_il DESC);
CREATE INDEX ix_gioco_trash_eliminato_il ON gioco_trash(eliminato_il DESC);

-- Trigger: audit log on game creation
CREATE TRIGGER tr_gioco_create_audit
AFTER INSERT ON gioco
FOR EACH ROW
BEGIN
  INSERT INTO gioco_audit (uid, operazione, modificato_da, campo, valore_nuovo)
  VALUES (NEW.uid, 'create', 'system', 'uid', NEW.uid);
END;

PRAGMA user_version = 4;
```

---

## Part 2: Edit Operations

### Edit PR Template

Create `.github/pull_request_template_edit.md`:

```markdown
## Edit Nintendo Switch Game

<!-- INSTRUCTIONS: Use this template to modify an existing game entry.
     Provide the game ID (UID) and the fields you want to change.
     Only fill in the fields you want to update — leave others empty.
-->

### Identify Game

**Game UID (required):**
<!-- Find this in the database or from a previous PR.
     Format examples:
     - nsw1:AAABCD (identified by Nintendo Code)
     - nsw1:ean:5000000000000 (identified by EAN)
     - nsw1:tmp:the_legend_of_zelda_breath_of_the_wild (temporary, by title)
-->

### Fields to Update

<!-- Leave blank if you don't want to change -->

**Title:** 

**Publisher:** 

**Release Date:** 
<!-- YYYY or YYYY-MM or YYYY-MM-DD -->

**Edition Name:** 

**Limited Edition:** 
<!-- Yes/No -->

### Price Updates

<!-- Only include if prices have changed -->

**Physical Cartridge Price (EUR):** 

**Digital eShop Price (EUR):** 

**Price Source:** 

**Price Verification Date:** 
<!-- YYYY-MM-DD when you verified the new prices -->

### Change Reason

**Why are you updating this entry?**
<!-- e.g., "Price correction from Deku Deals (2024-10-01)"
         "Edition name clarification"
         "Added missing Nintendo Code"
-->

---

## Checklist

- [ ] Game UID is correct (verified against database)
- [ ] Only changed fields that actually need updating
- [ ] Price changes have current verification date
- [ ] Provided clear reason for changes

---

<!-- Do not edit below — reserved for action status -->
<!-- EDIT_VALIDATION_START -->
<!-- EDIT_VALIDATION_END -->
```

### Edit Workflow

The edit workflow is similar but:
- Accepts an existing UID
- Only updates specified fields
- Logs the change in gioco_audit
- Requires approval from EngineerDogIta
- Soft-commits a new PR comment showing the diff

---

## Part 3: Delete Operations

### Delete PR Template

Create `.github/pull_request_template_delete.md`:

```markdown
## Delete Nintendo Switch Game

<!-- INSTRUCTIONS: Use this template to mark a game as deleted.
     The game data is NOT removed from the database — it's moved to trash.
     You can restore it later if needed.
-->

### Identify Game

**Game UID (required):**
<!-- Examples:
     - nsw1:AAABCD
     - nsw1:ean:5000000000000
-->

**Game Title:**
<!-- Confirm the title of the game you're deleting -->

### Reason for Deletion

**Why should this entry be removed?**
<!-- e.g., "Duplicate entry"
         "Game not physically released (digital only)"
         "Incorrect data that cannot be corrected"
         "Merged with another entry"
-->

### Permanent or Recoverable?

**Can this be restored later?**
- [ ] Yes, keep it in trash (soft delete)
- [ ] No, make it permanent (hard delete — cannot be restored)

---

## Checklist

- [ ] UID is correct and verified
- [ ] Game title matches the UID
- [ ] Reason for deletion is clear
- [ ] Confirmed whether this should be recoverable

---

<!-- Do not edit below — reserved for action status -->
<!-- DELETE_VALIDATION_START -->
<!-- DELETE_VALIDATION_END -->
```

---

## Part 4: GitHub Actions Workflows

### Workflow: `edit-game-pr.yml`

```yaml
name: Edit Game PR

on:
  pull_request:
    types: [opened, synchronize, edited]
    paths:
      - '.github/pull_request_template_edit.md'

permissions:
  contents: write
  pull-requests: write
  checks: write

jobs:
  validate-edit:
    runs-on: ubuntu-latest
    outputs:
      validation_status: ${{ steps.status.outputs.status }}
    
    steps:
      - name: Checkout
        uses: actions/checkout@v4
        with:
          fetch-depth: 0

      - name: Setup Python
        uses: actions/setup-python@v4
        with:
          python-version: '3.9'

      - name: Parse edit template
        id: parse
        run: |
          python3 scripts/parse_edit_pr.py \
            --pr-body "${{ github.event.pull_request.body }}" \
            --output /tmp/parsed_edit.json
        continue-on-error: true

      - name: Validate edit fields
        id: validate
        run: |
          python3 scripts/validate_edit_pr.py \
            --db-path db/catalogo.sqlite \
            --parsed /tmp/parsed_edit.json \
            --output /tmp/validated_edit.json
        continue-on-error: true

      - name: Check if game exists
        id: check_exists
        run: |
          python3 << 'EOF'
          import json
          with open('/tmp/validated_edit.json') as f:
            result = json.load(f)
          if result.get('game_found'):
            print("::set-output name=exists::true")
          else:
            print("::set-output name=exists::false")
          EOF
        continue-on-error: true

      - name: Generate diff preview
        id: diff
        run: |
          python3 scripts/generate_edit_diff.py \
            --db-path db/catalogo.sqlite \
            --validated /tmp/validated_edit.json \
            --output /tmp/diff_preview.json
        continue-on-error: true

      - name: Comment on PR (Success)
        if: steps.check_exists.outputs.exists == 'true'
        uses: actions/github-script@v7
        with:
          script: |
            const fs = require('fs');
            const diff = JSON.parse(fs.readFileSync('/tmp/diff_preview.json', 'utf8'));
            
            let diffTable = '| Field | Current | New |\n|-------|---------|-----|\n';
            for (const change of diff.changes) {
              diffTable += `| ${change.field} | \`${change.old_value}\` | \`${change.new_value}\` |\n`;
            }
            
            const comment = `✅ **Edit Validation Passed**

Game found: **${diff.game.title}** (\`${diff.game.uid}\`)

**Changes to apply:**

${diffTable}

**Reason**: ${diff.reason}

**Next step**: Wait for @EngineerDogIta to review and approve.`;
            
            github.rest.issues.createComment({
              issue_number: context.issue.number,
              owner: context.repo.owner,
              repo: context.repo.repo,
              body: comment
            });

      - name: Comment on PR (Game Not Found)
        if: steps.check_exists.outputs.exists == 'false'
        uses: actions/github-script@v7
        with:
          script: |
            const comment = `❌ **Game Not Found**

The game UID provided was not found in the database. 

**Possible reasons**:
- UID typo (check capitalization and format)
- Game has already been deleted
- Game never existed in the database

Please verify the UID and try again.`;
            
            github.rest.issues.createComment({
              issue_number: context.issue.number,
              owner: context.repo.owner,
              repo: context.repo.repo,
              body: comment
            });

      - name: Set commit status
        uses: actions/github-script@v7
        with:
          script: |
            const status = '${{ steps.check_exists.outputs.exists }}' === 'true' ? 'success' : 'failure';
            github.rest.repos.createCommitStatus({
              owner: context.repo.owner,
              repo: context.repo.repo,
              sha: context.payload.pull_request.head.sha,
              state: status,
              context: 'Game Edit Validation',
              description: status === 'success' ? 'Edit valid' : 'Game not found'
            });

  process-edit:
    name: Process Edit
    needs: validate-edit
    if: needs.validate-edit.outputs.validation_status == 'success'
    runs-on: ubuntu-latest
    
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Setup Python
        uses: actions/setup-python@v4
        with:
          python-version: '3.9'

      - name: Check if approved by EngineerDogIta
        id: check_approval
        uses: actions/github-script@v7
        with:
          script: |
            const reviews = await github.rest.pulls.listReviews({
              owner: context.repo.owner,
              repo: context.repo.repo,
              pull_number: context.issue.number
            });
            
            const approved = reviews.data.some(
              r => r.user.login === 'EngineerDogIta' && r.state === 'APPROVED'
            );
            console.log(`Approved: ${approved}`);
            console.log(`::set-output name=approved::${approved}`);

      - name: Process edit (only if approved)
        if: steps.check_approval.outputs.approved == 'true'
        run: |
          python3 scripts/process_edit_pr.py \
            --db-path db/catalogo.sqlite \
            --validated /tmp/validated_edit.json \
            --pr-number ${{ github.event.pull_request.number }} \
            --author "EngineerDogIta" \
            --output /tmp/edit_result.json
        continue-on-error: true

      - name: Export and rebuild
        if: success()
        run: |
          python3 scripts/db.py init
          python3 scripts/esporta.py
          python3 scripts/build.py
          python3 scripts/verify.py
        continue-on-error: true

      - name: Commit changes
        if: success()
        run: |
          git config user.email "github-actions[bot]@users.noreply.github.com"
          git config user.name "github-actions[bot]"
          git add db/catalogo.sqlite data/catalogo.json app/index.html
          git commit -m "Edit game from PR #${{ github.event.pull_request.number }}"
          git push origin HEAD:${{ github.head_ref }}

      - name: Comment on PR (Edit Success)
        if: success()
        uses: actions/github-script@v7
        with:
          script: |
            const fs = require('fs');
            const result = JSON.parse(fs.readFileSync('/tmp/edit_result.json', 'utf8'));
            
            const comment = `✅ **Edit Applied Successfully**

Game **${result.uid}** has been updated.

**Audit entry**:
- ID: ${result.audit_id}
- Changes: ${result.stats.fields_updated}
- Timestamp: ${result.timestamp}

Ready to merge.`;
            
            github.rest.issues.createComment({
              issue_number: context.issue.number,
              owner: context.repo.owner,
              repo: context.repo.repo,
              body: comment
            });

      - name: Add label
        if: success()
        uses: actions/github-script@v7
        with:
          script: |
            github.rest.issues.addLabels({
              issue_number: context.issue.number,
              owner: context.repo.owner,
              repo: context.repo.repo,
              labels: ['ready-to-merge']
            });
```

### Workflow: `delete-game-pr.yml`

```yaml
name: Delete Game PR

on:
  pull_request:
    types: [opened, synchronize, edited]
    paths:
      - '.github/pull_request_template_delete.md'

permissions:
  contents: write
  pull-requests: write
  checks: write

jobs:
  validate-delete:
    runs-on: ubuntu-latest
    
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Setup Python
        uses: actions/setup-python@v4
        with:
          python-version: '3.9'

      - name: Parse delete template
        id: parse
        run: |
          python3 scripts/parse_delete_pr.py \
            --pr-body "${{ github.event.pull_request.body }}" \
            --output /tmp/parsed_delete.json
        continue-on-error: true

      - name: Validate deletion request
        id: validate
        run: |
          python3 scripts/validate_delete_pr.py \
            --db-path db/catalogo.sqlite \
            --parsed /tmp/parsed_delete.json \
            --output /tmp/validated_delete.json
        continue-on-error: true

      - name: Comment on PR (Validation)
        uses: actions/github-script@v7
        with:
          script: |
            const fs = require('fs');
            const validated = JSON.parse(fs.readFileSync('/tmp/validated_delete.json', 'utf8'));
            
            if (validated.success) {
              const comment = `⚠️ **Delete Request Validated**

Game: **${validated.game.title}** (\`${validated.game.uid}\`)

**Reason**: ${validated.reason}

**Recovery**: ${validated.recoverable ? '✅ Can be restored from trash later' : '❌ Permanent deletion (cannot be restored)'}

**Action required**: @EngineerDogIta must review and approve this deletion.`;
              
              github.rest.issues.createComment({
                issue_number: context.issue.number,
                owner: context.repo.owner,
                repo: context.repo.repo,
                body: comment
              });
            } else {
              const comment = `❌ **Delete Validation Failed**

${validated.errors.join('\\n')}`;
              
              github.rest.issues.createComment({
                issue_number: context.issue.number,
                owner: context.repo.owner,
                repo: context.repo.repo,
                body: comment
              });
            }

  process-delete:
    name: Process Delete
    needs: validate-delete
    runs-on: ubuntu-latest
    
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Setup Python
        uses: actions/setup-python@v4
        with:
          python-version: '3.9'

      - name: Check if approved by EngineerDogIta
        id: check_approval
        uses: actions/github-script@v7
        with:
          script: |
            const reviews = await github.rest.pulls.listReviews({
              owner: context.repo.owner,
              repo: context.repo.repo,
              pull_number: context.issue.number
            });
            
            const approved = reviews.data.some(
              r => r.user.login === 'EngineerDogIta' && r.state === 'APPROVED'
            );
            console.log(`::set-output name=approved::${approved}`);

      - name: Process delete (only if approved)
        if: steps.check_approval.outputs.approved == 'true'
        run: |
          python3 scripts/process_delete_pr.py \
            --db-path db/catalogo.sqlite \
            --validated /tmp/validated_delete.json \
            --pr-number ${{ github.event.pull_request.number }} \
            --deleted-by "EngineerDogIta" \
            --output /tmp/delete_result.json
        continue-on-error: true

      - name: Export and rebuild
        if: success()
        run: |
          python3 scripts/db.py init
          python3 scripts/esporta.py
          python3 scripts/build.py
          python3 scripts/verify.py
        continue-on-error: true

      - name: Commit changes
        if: success()
        run: |
          git config user.email "github-actions[bot]@users.noreply.github.com"
          git config user.name "github-actions[bot]"
          git add db/catalogo.sqlite data/catalogo.json app/index.html
          git commit -m "Delete game from PR #${{ github.event.pull_request.number }}"
          git push origin HEAD:${{ github.head_ref }}

      - name: Comment on PR (Delete Success)
        if: success()
        uses: actions/github-script@v7
        with:
          script: |
            const fs = require('fs');
            const result = JSON.parse(fs.readFileSync('/tmp/delete_result.json', 'utf8'));
            
            const recoveryMsg = result.recoverable ? 
              `Can be restored with UID: ${result.uid}` : 
              'Permanent deletion (not recoverable)';
            
            const comment = `✅ **Delete Applied Successfully**

Game **${result.uid}** has been ${result.recoverable ? 'moved to trash' : 'permanently deleted'}.

${recoveryMsg}

**Audit entry**:
- Deleted by: EngineerDogIta
- Timestamp: ${result.timestamp}
- Reason: ${result.reason}

Ready to merge.`;
            
            github.rest.issues.createComment({
              issue_number: context.issue.number,
              owner: context.repo.owner,
              repo: context.repo.repo,
              body: comment
            });
```

---

## Part 5: Python Scripts

### `scripts/parse_edit_pr.py`

```python
"""Parse edit PR template."""
import json
import re
import sys
from argparse import ArgumentParser

def parse_edit_pr_body(body):
    """Extract fields from edit template."""
    data = {'uid': None, 'changes': {}, 'reason': None}
    
    for line in body.split('\n'):
        # Game UID line
        if 'Game UID' in line and ':' in line:
            match = re.search(r':\s*([a-zA-Z0-9:_-]+)', line)
            if match:
                data['uid'] = match.group(1).strip()
        
        # Change reason
        if 'Why are you updating' in line or 'Change Reason' in line:
            idx = body.index(line)
            rest = body[idx:].split('\n')[2:6]
            data['reason'] = ' '.join(rest).strip()
        
        # Individual field changes
        for field in ['title', 'publisher', 'release date', 'edition name', 
                      'physical cartridge price', 'digital eshop price', 
                      'price source', 'price verification date', 'limited edition']:
            if f'**{field.title()}:**' in line or f'**{field}:**' in line:
                match = re.search(r':\s*(.+)', line)
                if match:
                    value = match.group(1).strip()
                    if value:  # Only store non-empty changes
                        data['changes'][field.lower().replace(' ', '_')] = value
    
    return data

def main():
    parser = ArgumentParser()
    parser.add_argument('--pr-body', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    
    parsed = parse_edit_pr_body(args.pr_body)
    
    with open(args.output, 'w') as f:
        json.dump(parsed, f, indent=2)
    
    print(f"✅ Parsed edit PR: UID={parsed['uid']}, {len(parsed['changes'])} fields to change")

if __name__ == '__main__':
    main()
```

### `scripts/validate_edit_pr.py`

```python
"""Validate edit PR fields and check if game exists."""
import json
import re
import sys
from argparse import ArgumentParser
sys.path.insert(0, '.')
from db import apri, chiudi

def validate_edit(db_path, parsed):
    """Validate edit data and check game exists."""
    errors = []
    
    if not parsed.get('uid'):
        errors.append("❌ Game UID is required")
        return {'success': False, 'errors': errors, 'game_found': False}
    
    # Open DB and check if game exists
    c = apri(db_path)
    row = c.execute("SELECT uid, titolo, titolo_norm FROM gioco WHERE uid = ?",
                    (parsed['uid'],)).fetchone()
    chiudi(c)
    
    if not row:
        errors.append(f"❌ Game not found: {parsed['uid']}")
        return {'success': False, 'errors': errors, 'game_found': False}
    
    # Validate individual field changes
    for field, value in parsed.get('changes', {}).items():
        if field == 'release_date' and value:
            if not re.match(r'^\d{4}(-\d{2})?(-\d{2})?$', value):
                errors.append(f"❌ Invalid release date: '{value}' (use YYYY or YYYY-MM or YYYY-MM-DD)")
        
        elif field in ['price_physical', 'price_digital'] and value:
            try:
                float(value)
            except ValueError:
                errors.append(f"❌ Invalid price: '{value}' (must be a number)")
    
    result = {
        'success': len(errors) == 0,
        'errors': errors,
        'game_found': True,
        'uid': parsed['uid'],
        'title': row[1],
        'title_norm': row[2],
        'changes': parsed['changes'],
        'reason': parsed.get('reason')
    }
    
    return result

def main():
    parser = ArgumentParser()
    parser.add_argument('--db-path', required=True)
    parser.add_argument('--parsed', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    
    with open(args.parsed) as f:
        parsed = json.load(f)
    
    result = validate_edit(args.db_path, parsed)
    
    with open(args.output, 'w') as f:
        json.dump(result, f, indent=2)
    
    if not result['success']:
        for error in result['errors']:
            print(error, file=sys.stderr)
        sys.exit(1)
    
    print(f"✅ Edit validation passed: {len(result['changes'])} fields to update")

if __name__ == '__main__':
    main()
```

### `scripts/process_edit_pr.py`

```python
"""Apply edits to an existing game entry."""
import json
import sys
from argparse import ArgumentParser
from datetime import datetime
sys.path.insert(0, '.')
from db import apri, chiudi

def process_edit(db_path, validated, pr_number, author):
    """Apply field changes to game record."""
    c = apri(db_path)
    
    try:
        uid = validated['uid']
        changes = validated['changes']
        reason = validated.get('reason', 'No reason provided')
        
        # Map field names to column names
        field_map = {
            'title': 'titolo',
            'publisher': 'editore',
            'release_date': 'data_uscita',
            'edition_name': 'edizione',
            'limited_edition': 'edizione_limitata',
            'price_physical': None,  # Handled separately via osservazione
            'price_digital': None,   # Handled separately via osservazione
            'price_source': None,    # Handled separately via osservazione
            'price_verification_date': None  # Handled separately via osservazione
        }
        
        # Build UPDATE statement for gioco table
        update_cols = []
        update_vals = []
        for field, value in changes.items():
            col = field_map.get(field)
            if col and value:
                update_cols.append(f"{col}=?")
                update_vals.append(value)
        
        audit_entries = []
        
        if update_cols:
            update_vals.append(uid)
            update_sql = f"UPDATE gioco SET {', '.join(update_cols)} WHERE uid=?"
            c.execute(update_sql, update_vals)
            
            # Log to audit trail
            for field, value in changes.items():
                if field_map.get(field):
                    audit_entries.append({
                        'field': field,
                        'new_value': value
                    })
        
        # Handle price updates
        if 'price_physical' in changes and changes['price_physical']:
            c.execute("""
                INSERT INTO osservazione(gioco_uid,tipo,valore,valuta,fonte,data_lettura)
                VALUES(?,?,'listino_fisico',?,'EUR','pr',?)
                ON CONFLICT(gioco_uid,tipo,fonte) DO UPDATE SET
                  valore=excluded.valore, data_lettura=excluded.data_lettura
            """, (uid, 'listino_fisico', float(changes['price_physical']),
                  changes.get('price_verification_date', datetime.now().isoformat().split('T')[0])))
            audit_entries.append({
                'field': 'price_physical',
                'new_value': changes['price_physical']
            })
        
        if 'price_digital' in changes and changes['price_digital']:
            c.execute("""
                INSERT INTO osservazione(gioco_uid,tipo,valore,valuta,fonte,data_lettura)
                VALUES(?,?,'listino_digitale',?,'EUR','pr',?)
                ON CONFLICT(gioco_uid,tipo,fonte) DO UPDATE SET
                  valore=excluded.valore, data_lettura=excluded.data_lettura
            """, (uid, 'listino_digitale', float(changes['price_digital']),
                  changes.get('price_verification_date', datetime.now().isoformat().split('T')[0])))
            audit_entries.append({
                'field': 'price_digital',
                'new_value': changes['price_digital']
            })
        
        # Log to audit table
        for entry in audit_entries:
            c.execute("""
                INSERT INTO gioco_audit(uid,operazione,modificato_da,campo,valore_nuovo,
                                       pr_numero,note)
                VALUES(?,?,?,?,?,?,?)
            """, (uid, 'update', author, entry['field'], entry['new_value'], pr_number, reason))
        
        c.commit()
        chiudi(c)
        
        return {
            'success': True,
            'uid': uid,
            'stats': {'fields_updated': len(audit_entries)},
            'audit_id': c.execute("SELECT last_insert_rowid()").fetchone()[0],
            'timestamp': datetime.now().isoformat()
        }
    
    except Exception as e:
        c.rollback()
        chiudi(c)
        return {
            'success': False,
            'error': str(e)
        }

def main():
    parser = ArgumentParser()
    parser.add_argument('--db-path', required=True)
    parser.add_argument('--validated', required=True)
    parser.add_argument('--pr-number', type=int, required=True)
    parser.add_argument('--author', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    
    with open(args.validated) as f:
        validated = json.load(f)
    
    result = process_edit(args.db_path, validated, args.pr_number, args.author)
    
    with open(args.output, 'w') as f:
        json.dump(result, f, indent=2)
    
    if not result['success']:
        print(result['error'], file=sys.stderr)
        sys.exit(1)
    
    print(f"✅ Edit processed: {result['uid']} updated with {result['stats']['fields_updated']} changes")

if __name__ == '__main__':
    main()
```

### `scripts/parse_delete_pr.py`

```python
"""Parse delete PR template."""
import json
import re
import sys
from argparse import ArgumentParser

def parse_delete_pr_body(body):
    """Extract deletion request from template."""
    data = {'uid': None, 'reason': None, 'recoverable': True}
    
    for line in body.split('\n'):
        # Game UID
        if 'Game UID' in line and ':' in line:
            match = re.search(r':\s*([a-zA-Z0-9:_-]+)', line)
            if match:
                data['uid'] = match.group(1).strip()
        
        # Reason
        if 'Why should this entry be removed' in line:
            idx = body.index(line)
            rest = body[idx:].split('\n')[2:6]
            data['reason'] = ' '.join(rest).strip()
        
        # Recovery preference
        if '- [ ] No, make it permanent' in body or 'make it permanent' in line:
            if line.startswith('- [x]'):  # Checkbox is checked
                data['recoverable'] = False
        elif '- [ ] Yes, keep it in trash' in body or 'keep it in trash' in line:
            if line.startswith('- [x]'):
                data['recoverable'] = True
    
    return data

def main():
    parser = ArgumentParser()
    parser.add_argument('--pr-body', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    
    parsed = parse_delete_pr_body(args.pr_body)
    
    with open(args.output, 'w') as f:
        json.dump(parsed, f, indent=2)
    
    recovery_text = 'recoverable (trash bin)' if parsed['recoverable'] else 'permanent'
    print(f"✅ Parsed delete PR: UID={parsed['uid']}, {recovery_text}")

if __name__ == '__main__':
    main()
```

### `scripts/validate_delete_pr.py`

```python
"""Validate delete request."""
import json
import sys
from argparse import ArgumentParser
sys.path.insert(0, '.')
from db import apri, chiudi

def validate_delete(db_path, parsed):
    """Validate deletion request and check game exists."""
    errors = []
    
    if not parsed.get('uid'):
        errors.append("❌ Game UID is required")
    
    if not parsed.get('reason'):
        errors.append("❌ Reason for deletion is required")
    
    if errors:
        return {'success': False, 'errors': errors, 'game_found': False}
    
    # Check if game exists
    c = apri(db_path)
    row = c.execute("SELECT uid, titolo, piattaforma FROM gioco WHERE uid = ?",
                    (parsed['uid'],)).fetchone()
    chiudi(c)
    
    if not row:
        errors.append(f"❌ Game not found: {parsed['uid']}")
        return {'success': False, 'errors': errors, 'game_found': False}
    
    return {
        'success': True,
        'errors': [],
        'game_found': True,
        'uid': row[0],
        'title': row[1],
        'platform': row[2],
        'reason': parsed['reason'],
        'recoverable': parsed.get('recoverable', True)
    }

def main():
    parser = ArgumentParser()
    parser.add_argument('--db-path', required=True)
    parser.add_argument('--parsed', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    
    with open(args.parsed) as f:
        parsed = json.load(f)
    
    result = validate_delete(args.db_path, parsed)
    
    with open(args.output, 'w') as f:
        json.dump(result, f, indent=2)
    
    if not result['success']:
        for error in result['errors']:
            print(error, file=sys.stderr)
        sys.exit(1)
    
    recovery = 'recoverable' if result['recoverable'] else 'permanent'
    print(f"✅ Delete validation passed: {result['uid']} ({recovery})")

if __name__ == '__main__':
    main()
```

### `scripts/process_delete_pr.py`

```python
"""Move game to trash or permanently delete."""
import json
import sys
from argparse import ArgumentParser
from datetime import datetime
sys.path.insert(0, '.')
from db import apri, chiudi

def process_delete(db_path, validated, pr_number, deleted_by):
    """Move game to trash or permanently delete it."""
    c = apri(db_path)
    
    try:
        uid = validated['uid']
        reason = validated['reason']
        recoverable = validated['recoverable']
        
        # Fetch game details before deletion
        row = c.execute("SELECT * FROM gioco WHERE uid=?", (uid,)).fetchone()
        if not row:
            raise ValueError(f"Game {uid} not found")
        
        if recoverable:
            # Soft delete: move to trash
            c.execute("""
                INSERT INTO gioco_trash(uid, piattaforma, titolo, data_uscita, codice_nintendo,
                                       eliminato_da, motivo, può_ripristinare)
                VALUES(?, ?, ?, ?, ?, ?, ?, 1)
            """, (row[0], row[1], row[2], row[3], row[4], deleted_by, reason))
            
            # Don't actually delete the game row — mark it as trashed in status
            # (or you could add a 'status' column to gioco)
            # For now, just log it
        else:
            # Hard delete: permanent removal
            c.execute("DELETE FROM codice_a_barre WHERE gioco_uid=?", (uid,))
            c.execute("DELETE FROM osservazione WHERE gioco_uid=?", (uid,))
            c.execute("DELETE FROM titolo_alt WHERE gioco_uid=?", (uid,))
            c.execute("DELETE FROM gioco WHERE uid=?", (uid,))
            
            # Record in trash that it's permanent
            c.execute("""
                INSERT INTO gioco_trash(uid, piattaforma, titolo, data_uscita, codice_nintendo,
                                       eliminato_da, motivo, può_ripristinare)
                VALUES(?, ?, ?, ?, ?, ?, ?, 0)
            """, (row[0], row[1], row[2], row[3], row[4], deleted_by, reason))
        
        # Log to audit
        c.execute("""
            INSERT INTO gioco_audit(uid, operazione, modificato_da, pr_numero, note)
            VALUES(?, 'delete', ?, ?, ?)
        """, (uid, deleted_by, pr_number, reason))
        
        c.commit()
        chiudi(c)
        
        return {
            'success': True,
            'uid': uid,
            'recoverable': recoverable,
            'reason': reason,
            'timestamp': datetime.now().isoformat()
        }
    
    except Exception as e:
        c.rollback()
        chiudi(c)
        return {
            'success': False,
            'error': str(e)
        }

def main():
    parser = ArgumentParser()
    parser.add_argument('--db-path', required=True)
    parser.add_argument('--validated', required=True)
    parser.add_argument('--pr-number', type=int, required=True)
    parser.add_argument('--deleted-by', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    
    with open(args.validated) as f:
        validated = json.load(f)
    
    result = process_delete(args.db_path, validated, args.pr_number, args.deleted_by)
    
    with open(args.output, 'w') as f:
        json.dump(result, f, indent=2)
    
    if not result['success']:
        print(result['error'], file=sys.stderr)
        sys.exit(1)
    
    recovery_text = 'moved to trash' if result['recoverable'] else 'permanently deleted'
    print(f"✅ Delete processed: {result['uid']} {recovery_text}")

if __name__ == '__main__':
    main()
```

---

## Part 6: Restore Operations (Manual)

To restore a deleted game, you have two options:

### Option A: Manual SQL Query
```sql
-- Restore from trash
SELECT * FROM gioco_trash WHERE uid = 'nsw1:AAABCD';

-- If recoverable (può_ripristinare = 1), update the audit and remove from trash
INSERT OR REPLACE INTO gioco (uid, piattaforma, titolo, ...) 
SELECT uid, piattaforma, titolo, ... FROM gioco_trash WHERE uid = 'nsw1:AAABCD';

UPDATE gioco_trash SET stato='active', data_ripristino=datetime('now'), ripristinato_da='EngineerDogIta'
WHERE uid = 'nsw1:AAABCD';

DELETE FROM gioco_trash WHERE uid = 'nsw1:AAABCD';
```

### Option B: Restore PR Template (Optional)

Create `.github/pull_request_template_restore.md`:

```markdown
## Restore Deleted Game

**Game UID (from trash):**

**Reason for restoration:**
```

Then add an `restore-game-pr.yml` workflow similar to edit/delete.

---

## Part 7: Audit Log Queries

### View all changes to a game
```sql
SELECT audit_id, operazione, modificato_da, modificato_il, campo, valore_vecchio, valore_nuovo, pr_numero
FROM gioco_audit
WHERE uid = 'nsw1:AAABCD'
ORDER BY modificato_il DESC;
```

### View trash bin
```sql
SELECT uid, titolo, eliminato_da, eliminato_il, motivo, può_ripristinare
FROM gioco_trash
ORDER BY eliminato_il DESC
LIMIT 50;
```

### View deletion history
```sql
SELECT uid, operazione, modificato_da, modificato_il, note
FROM gioco_audit
WHERE operazione IN ('delete', 'restore')
ORDER BY modificato_il DESC;
```

---

## Part 8: Updated Deployment Checklist

### New Files
- [ ] `db/migrazioni/0004_trash_system.sql`
- [ ] `.github/pull_request_template_edit.md`
- [ ] `.github/pull_request_template_delete.md`
- [ ] `.github/workflows/edit-game-pr.yml`
- [ ] `.github/workflows/delete-game-pr.yml`
- [ ] `scripts/parse_edit_pr.py`
- [ ] `scripts/validate_edit_pr.py`
- [ ] `scripts/generate_edit_diff.py` (optional preview)
- [ ] `scripts/process_edit_pr.py`
- [ ] `scripts/parse_delete_pr.py`
- [ ] `scripts/validate_delete_pr.py`
- [ ] `scripts/process_delete_pr.py`

### Updated Files
- [ ] `db/schema.sql` (add gioco_trash and gioco_audit tables)
- [ ] `docs/GITHUB_ACTIONS_PLAN.md` (this document)

### Testing
- [ ] Test edit workflow with sample PR
- [ ] Test delete workflow (recoverable)
- [ ] Test delete workflow (permanent)
- [ ] Test trash queries
- [ ] Test audit log
- [ ] Verify data integrity after operations

---

## Summary: Operations Matrix

| Operation | Template | Workflow | Script | Approval | Reversible |
|-----------|----------|----------|--------|----------|-----------|
| **Add** | `pull_request_template.md` | `validate-game-pr.yml`, `process-game-pr.yml` | `validate_game_pr.py`, `process_game_pr.py` | EngineerDogIta | ❌ (via delete) |
| **Edit** | `pull_request_template_edit.md` | `edit-game-pr.yml` | `validate_edit_pr.py`, `process_edit_pr.py` | EngineerDogIta | ✅ (audit trail) |
| **Delete (soft)** | `pull_request_template_delete.md` | `delete-game-pr.yml` | `validate_delete_pr.py`, `process_delete_pr.py` | EngineerDogIta | ✅ (trash bin) |
| **Delete (hard)** | Same template, checkbox | Same workflow | Same scripts | EngineerDogIta | ❌ (permanent) |
| **Restore** | Manual SQL or template | (optional workflow) | (optional script) | EngineerDogIta | ✅ |

