# Security

Orbit·76 General Store is a small shop for learning and local use. It is not meant to be put on the internet as it is: the README lists what is still missing under "Known gaps and roadmap", and the sample accounts have passwords that everyone can look up.

## Reporting a problem

Please open an issue. Say which request or page is affected, what happens and what you expected instead. Because the app only runs on people's own computers, there is no need to report in private. Leave out real passwords and other personal data.

Only the current state of the `main` branch is maintained.

## What is tested

`tests/test_security.py`, `tests/test_requests.py` and `tests/test_passwords.py` check that

- search terms, sort orders, names and passwords never become part of an SQL query
- text from users is only sent as JSON, all scripts escape it before it goes into a page, and no page needs inline scripts
- nothing outside the site's folders is served, and a request cannot find out which other files exist
- every endpoint that needs an account refuses visitors, and the admin console refuses members
- orders of other people look the same as orders that do not exist
- rights, balance and prices cannot be set through a request
- other sites cannot send requests that change something for a logged-in user
- a new password ends every other session of the account
- only images can be uploaded, whatever the file is called
- parallel requests cannot spend money or stock twice, or refund an order twice
- every answer carries the security headers, errors included
- passwords are stored as salted hashes, and guessing them is limited

Please only test your own copy.
