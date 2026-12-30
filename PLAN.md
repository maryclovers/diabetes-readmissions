# The plan

I wrote this before I looked at any result, and it is the first commit in this repository so that you can check. At this point I had only opened the file, counted the rows and looked at how much was blank.

## The question

When somebody with diabetes is in hospital, does checking their HbA1c go with fewer of them coming back within 30 days? HbA1c is the blood test that shows roughly what a person's sugar has been like over the last 2 to 3 months.

## Who counts

- The first hospital stay for each patient, so that somebody who comes in 10 times does not count 10 times.
- Not the people who died in hospital or went to a hospice, because they could not come back.
- Not people who were still in hospital when the record was made.
- Not newborns.

## What I am comparing

- **Checked** means there is an HbA1c result for that stay, whatever it said.
- **Back within 30 days** means `readmitted` is `<30`. Everyone else, including people who came back later, counts as no.

## Making it a fair comparison

People do not get this test at random. So I will compare people who look alike on the things that were already true when they came in: age, sex, race, how they were admitted and where from, the specialty that looked after them, the main reason for the stay, how many diagnoses they had, and how many hospital, emergency and clinic visits they had in the year before.

I will not adjust for changes to their diabetes medicines, or how many medicines and tests they had. Those can happen because of the result, so adjusting for them could hide the very thing I am looking for.

Length of stay is awkward. Being in longer gives you more chances to be tested, and being sicker keeps you in longer. The main analysis leaves it out and I will show what happens when it goes in.

## The main result

The difference in risk between the two groups after weighting them to look alike, with a 95% range from 500 bootstrap samples.

## Checks I am promising now

1. A table of how different the two groups were before and after weighting. Anything still more than 0.1 standard deviations apart gets reported.
2. The same answer worked out a second way, with ordinary logistic regression.
3. The same answer with length of stay added.
4. Split by whether diabetes was the main reason for the stay. An earlier paper on this data found it mattered.
5. How strong something I cannot see would have to be to explain the result away (an E-value).

## What would make me say it does not matter

If the 95% range includes zero, I will say I found no clear difference, and I will not go looking for a group where there is one.
