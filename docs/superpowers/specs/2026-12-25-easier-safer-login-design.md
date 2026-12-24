# Easier and safer login: design

Approved in conversation on 2026-12-25. Built on `feat/hinglish-supervisor-app`.

## Why

Supervisors sign in on a phone every day and find long passwords hard. The app is on the public internet and nothing limits guessing, so easy passwords are not an option. Signing in should be rare and simple instead.

## What changes

1. **Stay signed in.** 30 days for supervisors, 8 hours for owners.
2. **Show password** button on the sign-in page.
3. **Wrong passwords.** The fifth wrong try in a row makes that email wait 15 minutes, even with the right password. Phones already signed in keep working.
4. **Change password.** Anyone can change their own by entering the current one. An owner can set a new one for a supervisor. Either signs out that person's other phones.
5. **Owner forgot the password:** `scripts/reset_password.py`, run against the database.

## Approaches

- **Longer sign-in with a session number per user (chosen).** The number is in the user row and in the token; changing the password raises it, which ends older sign-ins. No new tables.
- **A table of sessions.** Allows signing out one phone, but is more than was asked for.
- **A 4-digit PIN.** Easiest to type, but guessed in about 10 days even with the limit. Not chosen.

## Decisions

- Tokens issued before this change stay valid until they expire.
- Wrong "current password" entries count towards the limit too, so an unlocked phone cannot be used to guess it.
- A wrong current password answers 400, because the app signs out on 401.
- An owner cannot reset another owner in the app.
- At 320 px the header has no room for another link. A person icon replaces "Sign out" and opens an Account page with the password form and Sign out.
- Someone who knows an email can keep it waiting. Accepted, because signed-in phones are not affected.

## Simple logins (added the same day)

The owner asked for logins that are simple to type.

- **Short login names**, such as `ram`: 2 to 30 letters, digits, dots, dashes or underscores, in small letters. Emails keep working.
- **Supervisors use a random 6-digit PIN.** With five tries every 15 minutes, guessing one takes about three years on average. Obvious PINs (111111, 123456, 121212) are refused. A password of 8 or more characters also works.
- **Owners need 8 or more characters, not only digits**, because their login approves stock and sets PINs.
- **The owner adds supervisors in the app** with a name, a login name and a PIN, and can change either later. A supervisor needs no email.
- The sign-in page opens the number keypad, with a button to switch to letters. The phone remembers which was used.
