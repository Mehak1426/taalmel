# Demo video script (target 2:55, hard limit 3:00)

**Rule:** everything shown must really work. No staged AWS screens, no prerecorded results passed off as live, and no synthetic sample shown as a real dancer. If processing is slow, cut the waiting in the edit and say "(sped up)" on screen.

## Before recording
- Use a **fresh browser profile** with no other tabs; close notifications; zoom 110%.
- AWS console: sign in as a **read-only** user; hide the account ID (or blur it in the edit). Never show access keys, `.env` files, the session token, or a presigned URL (the long `x-amz-signature` text).
- Use your own consented clips and licensed or royalty-free music. Keep the licence proof in the team drive.
- Do one full run first so Lambda is warm.
- Backup: record each segment separately (OBS or the Windows Game Bar, Win+G). If a live run fails on Sunday, use the segment recorded earlier in the week, **as long as it shows the same build**.

## Timeline
| Time | Who | Screen | Narration (suggested; say it your own way) |
|---|---|---|---|
| 0:00-0:20 | Bhavagna (on camera, then dancing) | you + cousins rehearsing | "It's wedding season. Every December our family learns a sangeet dance from a YouTube video, and nobody can tell what they're doing wrong. And some steps are just too hard for some of us." |
| 0:20-0:45 | Bhavagna | Upload screen: pick reference + rehearsal, consent tick, Analyse; progress "Finding the dancer..." | "TaalMel finds the dancer in both videos right in the browser, lines them up using the music, and compares every count." |
| 0:45-1:05 | Bhavagna | Results: scores, side-by-side skeletons, red counts, click count 10, tip; switch to Hindi | "Posture and timing are scored separately. It even notices I'm half a beat late, and it gives tips in Hindi." |
| 1:05-2:05 | Bhavagna | Flag counts 17-20 > Find a simpler move > looping original vs alternative with the count number > steps > Accept > Practise again > before/after table | "Here's the part no tutorial does: the dance adapts to you. I flag the turn, and TaalMel picks a simpler move from our library that fits the same four counts and starts and ends where the dance does. I accept it and practise again: the section score goes up." |
| 2:05-2:40 | Diksha | AWS console: S3 bucket (Block public access ON, lifecycle 3 days, objects under sessions/), DynamoDB item status `completed`, CloudWatch worker log REPORT line, Bedrock (coaching response `source: bedrock`), SAM template / CloudFormation stack | "Uploads go straight to a private S3 bucket with presigned URLs and are deleted after three days. API Gateway and Lambda start an async job, which DynamoDB tracks. The worker runs our Python engine in a container. Amazon Bedrock turns the measured differences into coaching, and it only ever sees numbers, never the video." |
| 2:40-2:55 | Mehak | app closing shot | "TaalMel: practise at your own pace, and when a step is too hard, the dance adapts to you. Built in four days on AWS." |

## After recording
- Edit to **2:55 or less**. Add captions (accessibility, plus Hindi lines subtitled in English).
- Upload to YouTube as **Unlisted** (or Public). Open the link in a **signed-out / incognito** window to check it plays.
- Put the link in the writeup and the submission form.
