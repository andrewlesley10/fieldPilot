# PlantCare Services • mock interview

This fictional exchange explores the dispatch process described in the [brief](BUILD_BRIEF.md). The speaker is a simulated Head of Service Operations. The incident, timing breakdown and workload estimates below are assumptions to test with operations.

**Walk me through the last ticket on a busy morning. Where did the time go?**

> A customer logged a fault at eight. Both of us were on calls. I picked it up at nine, took five minutes to work out which machine it was and set a priority. Ten more minutes reading past jobs and checking the manual. Five minutes to call two techs. Neither answered. An hour later one called back. I spent ten minutes confirming the slot, writing up the job and updating the incident. It was half ten before we had a name on it.

| Local time | Activity | Elapsed minutes | Dispatcher minutes |
|---|---|---:|---:|
| 08:00–09:00 | Waiting in the queue | 60 | 0 |
| 09:00–09:05 | Identify asset and set priority | 5 | 5 |
| 09:05–09:15 | Check history and manual | 10 | 10 |
| 09:15–09:20 | Call technicians | 5 | 5 |
| 09:20–10:20 | Wait for a callback while handling other cases | 60 | 0 |
| 10:20–10:30 | Confirm slot and record assignment | 10 | 10 |
| **Total** | | **150** | **30** |

**What makes you interrupt another job?**

> Smoke or sparks, even if the caller sounds relaxed. If the entire line has stopped I want that near the top of the queue. If a spare is handling the load, I need to know that too. A capitalised subject line tells me very little.

**How do you choose between technicians?**

> First I need someone qualified whose certificate will still be valid for the job. Then I check the shift, what they're already doing and how long it takes to get here. When both can make it, show me who's worked on that machine before and who's already overloaded.

**Which mistake would you most like to prevent?**

> We sent the nearest person for a resaw problem. They knew the saw but couldn't take the hydraulic work. We lost the morning arranging a second visit. I'd rather know immediately if nobody qualified can get there.

**Which decisions would you delegate?**

> Give me a shortlist, the evidence, the manual warnings and a draft. Let me correct it or say why I'm rejecting it. If the customer adds a new symptom while I'm reading, show me what changed before anything goes back. Leave the customer conversation with us.

**What counts as faster?**

> Show me when we first recognised the problem and when the technician was actually assigned. If the system can't identify the machine, tell us quickly. Don't count that as an assignment. I also want to know how long we spent actively working each ticket.

Before a live pilot, collect incident timestamps, observe active handling time across both shifts and verify qualification records. Check the definitions of urgent, assignment and arrival against the service agreement. This single example does not establish a real average or a staffing model.
