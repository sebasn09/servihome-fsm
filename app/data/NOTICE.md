# Weak password list

`weak-passwords.txt` contains common passwords that administrators cannot use. The application reads it
locally, and never sends passwords to another service.

## Origin

| | |
|---|---|
| **Original data** | [Pwned Passwords](https://haveibeenpwned.com/Passwords), from Have I Been Pwned. Its API documentation states that it has no licensing or attribution requirements |
| **Publisher** | The UK National Cyber Security Centre (NCSC), which published the 100,000 most used ones in 2019. Its website content uses the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/), unless stated otherwise. The original file is no longer on its website |
| **Copy used** | [SecLists](https://github.com/danielmiessler/SecLists), `Passwords/Common-Credentials/100k-most-used-passwords-NCSC.txt`, commit `1a7bb9127eca9e6ff2fc0301c597fe6e16a0cb56`. SecLists removed duplicates and damaged entries |
| **SHA-256 of that copy** | `c2e5696882c603b76bb67a47ee970897e5a76fc4c3f5547abe3d0ca340c576e0` |

Contains public sector information licensed under the Open Government Licence v3.0.

## Changes

- Only the entries with 15 or more characters are kept, because shorter passwords are always rejected.
- Entries that contain `@` are removed, because some are email addresses.
- The entries are normalized with NFC, converted to lowercase and sorted, without duplicates.

326 entries remain.

## SecLists license

MIT License

Copyright (c) 2018 Daniel Miessler

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
