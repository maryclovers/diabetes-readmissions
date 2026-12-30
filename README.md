# Diabetes Readmission Study

**Who comes back to hospital.**

I wanted to know if checking a diabetic patient's HbA1c while they are in hospital goes with fewer of them coming back within 30 days. It makes sense that it would. Somebody looks at their sugar properly, the medicines get sorted out, they go home in better shape. I had 69,962 patients to look at, and I could not show that it does.

If you just compare the two groups it looks good. 8.4% of the people who were tested came back, against 9.1% of the people who were not, and you could write a very nice headline with that. But the two groups were different people to begin with. The ones who got tested were more likely to have come in through the emergency room and more likely to be there because of their diabetes in the first place. Once I weighted the groups so that they looked alike, the gap shrank to 0.3 fewer people for every 100 tested, and the range goes from 0.8 fewer to 0.2 more. Zero is in there. So I found no clear difference, and that is my answer.

![The result four ways](figures/result.png)

## I wrote the plan first

[PLAN.md](PLAN.md) is the first commit in this repository and it went in before I had run anything. I did that because with this much data you can always find something if you keep looking. The plan says who counts, what I adjust for, and that if the range includes zero then I say so and I do not go hunting for a group where it works.

## How I made it fair

This is the part I would want somebody to ask me about. I took what was already true about each person when they came in, 47 columns of it, things like age, how they were admitted, the main reason for the stay and how often they had been in hospital the year before. Then I worked out how likely each person was to get the test. Somebody who was very unlikely to get it and got it anyway counts for more, because they are the best comparison for all the similar people who did not.

![How different the groups were](figures/balance.png)

17 of those 47 were too far apart before, and none of them were after.

I left out anything that could have happened because of the test, like changing their medicines. If the test works by getting the medicines changed, and I adjust for the medicines, then I have adjusted away the answer.

I worked it out a second way with ordinary regression and got 0.3 fewer in every 100. This page said 0.4 until I [did the whole study again in R](https://github.com/maryclovers/readmissions-in-r) and the two did not match. The Python had stopped before it had settled, so it was my mistake, and now they agree. Adding length of stay gave 0.5 fewer, and that range only just touches zero. For people who came in because of their diabetes it was 1 fewer, and with only 5,747 of them the range is wide. They all lean the same way, so there might be something small in there, and this data cannot settle it. The plan also promised an E-value, which says how strong something hidden would have to be to explain the result away. It is 1.2 for the gap itself and 1 for the edge of the range, which means nothing hidden is needed at all.

## What it cannot prove

Even if I had found a gap, this is not a trial. Nobody decided by coin toss who got tested. A doctor who remembers to order the test might be a doctor who does everything else well too, and I cannot see that anywhere in the file.

The data is also old and American, 130 hospitals between 1999 and 2008. About half the patients have no specialty recorded. And if somebody went back to a different hospital, this file might not know.

## Run it

```bash
pip install -r requirements.txt
python study.py            # downloads the data, takes about 10 minutes
python -m pytest
```

The tests make up patients where I already know the right answer, and check that the method finds it when the simple comparison gets it wrong. Every number on this page is in `results.json`.

Built by Clovers Akitoye. The data is [Diabetes 130-US Hospitals](https://archive.ics.uci.edu/dataset/296/diabetes+130-us+hospitals+for+years+1999-2008) from the UCI repository, CC BY 4.0, with names already removed. It comes from [Strack and colleagues, 2014](https://doi.org/10.1155/2014/781670), who looked at the same question a different way.
