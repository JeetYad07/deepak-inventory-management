# Daily database backup

**Status:** approved on 25 December 2026. The tools are built and tested on a computer, and not yet set up on GitHub and Neon. Facts about Neon and GitHub were read from their documentation on 25 December 2026.

## Why

The app will hold real wages and payments. If they are lost or damaged, the owner cannot show who was paid what.

What exists today is Neon's free plan: it can go back at most **6 hours** (and 1 GB of changes), keeps one snapshot made by hand, and has no scheduled backups. A mistake noticed the next morning cannot be undone.

## Goals

- One complete copy every night, kept outside Neon.
- Every copy is proved by restoring it, not just saved.
- The owner's data is unreadable to anyone who gets hold of the file.
- Written restore steps that have been carried out once for real.

**Not goals:** a second live server, copies every few minutes, a backup screen in the app, backups for several clients (the same setup is repeated for each when they come).

**Must never happen:** a backup, or a log with names or wages in it, in the public repository; a restore that writes over the live database.

## Approaches

| | What it is | For | Against |
|---|---|---|---|
| **A. Private GitHub repository (recommended)** | A nightly GitHub Actions job copies, tests, encrypts and keeps the file there | No new company or account, separate from Neon, fits in the free allowance | Up to a day of entries can be lost; GitHub may start late or occasionally skip a night |
| B. Neon's paid plan only | Scheduled backups and up to 7 days of history | Least work, restores to a chosen minute | Copies sit in the same account as the database, so losing the account loses both; history longer than a day is extra |
| C. Cloudflare R2 storage | As A, with files kept in R2 (10 GB free, deletes old files by itself) | Room for many clients | Another account and more keys to look after |

A first. **Add B when a client starts paying:** the two cover different accidents. Move to C if the files outgrow GitHub's 500 MB.

## How it works

A new **private** repository, `factory-backups`, holds one workflow and nothing from the app. Every night at about 11:40 pm India time (18:10 UTC, away from the busy start of the hour), and whenever it is started by hand, it:

1. Copies the database with `pg_dump` 18 over Neon's direct (not pooled) connection.
2. Restores the copy into an empty temporary PostgreSQL 18 inside the job.
3. Checks it: every table is there, no table has fewer rows than the live one had just before the copy, and there is an owner login.
4. Encrypts it with a public key. The job never has the private key that opens it.
5. Keeps the encrypted file: nightly ones for 30 days, those from the 1st and 2nd of a month for 400 days, the longest GitHub allows (two days, because a late run can start after midnight).

If any step fails, the run fails and GitHub emails the person who set the schedule. The log shows table names and row counts only.

**Access:** the job signs in to Neon as a new user, `backup_reader`, which can read but not change anything. Its connection string is a secret of the private repository.

## What only the owner of the accounts does

1. Create the private repository.
2. Run one supplied SQL statement in Neon to add `backup_reader`, with a password they make themselves.
3. Save its connection string as a repository secret.
4. Run one supplied command to make the key pair, and keep the private key in a password manager **and** in one offline place. **Without the private key no backup can be opened.**

## Restoring

1. Download the chosen file and open it with the private key.
2. Restore it into a **new** Neon database. The live one is not touched.
3. Check wages and the newest entries there.
4. Change `DATABASE_URL` in Render to the new database.
5. Keep the old database until everyone agrees the data is right.

For a mistake noticed within 6 hours, use Neon's own restore first: it loses less.

## Known limits

- Entries made since the last nightly copy can be lost, unless Neon's own history still covers them.
- A skipped night sends no email, because nothing ran. Look at the list of runs once a week until an alert is added.
- Someone who takes over the GitHub account could delete the copies. Turn on two-step sign-in, and download the monthly file to a computer.

## Done when

- A run started by hand passes, and the next nightly one passes by itself.
- A deliberately damaged copy makes the run fail.
- The restore steps have been followed from the encrypted file to a temporary database, and the app opens on it with the right wages.
- The restore steps are in the README of the private repository, and the main README points to them without details.
