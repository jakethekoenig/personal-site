Between March 14, 2023 when GPT-4 was released and June 20, 2024 when Sonnet 3.5 was released not all that much happened in terms of intelligence increases.

OpenAI released many models during that period: updated versions of gpt-4, gpt-4-turbo and gpt-4o. And on some dimensions they were all better: cheaper, larger contexts, more up to date. But on raw intelligence none of them were much better. They couldn't follow complicated instructions better, make better inferences or write better code. Thanks to OpenAI's [openness](https://openai.com/index/perplexity-and-intelligence/) we now have confirmation of what we could intuitively feel using their models: they simply didn't make progress in pre-training for a long time after GPT-4.

<figure class='landscape'>
<img src='/asset/openai_perplexity.png' alt='Perplexity of OpenAI models.'>
</figure>

If it weren't for [Anthropic](https://www.anthropic.com/research/measuring-capabilities-pacing-frontier) it's a little unclear how long this winter would have been. Claude 1 through today has a much smoother descent in perplexity though it also flattens for a fairly long time from Sonnet 3.5 to Opus 4. As Anthropic pushes perplexity lower and lower OpenAI is basically stuck at the GPT-4 level even as it released GPT-5 to a somewhat bad reception. GPT-4.5 is an impractical low loss detour. It wasn't until February 2026 with GPT 5.3-Codex that OpenAI gets meaningfully past its nearly 3 year old GPT-4 and then finally figures out how to consistently make progress and release models with gpt-5.6 that are received as well as Anthropic's (from my viewpoint on Twitter). 

<figure class='landscape'>
<img src='/asset/anthropic_perplexity.png' alt='Perplexity of Anthropic models.'>
</figure>

Google, Meta, Mistral, DeepSeek and others were releasing models but none of them could figure out how to surpass GPT-4 during this period. Only Anthropic. It would be interesting to see their model perplexities. It's very plausible to me in a counterfactual world without Anthropic the AI field would have entered a deep long winter around 2025. People said things like "Even if all AI progress stops here GPT-4 level intelligences will transform the world". Now we'll never know but it seems unlikely. Of course in the counterfactual world without Anthropic, OpenAI and other labs would have had a lot more talent.

__Why?__ At the time there was a lot of speculation that current methods were limited by the expert human level. Through the training process the model could learn to be as smart as the smartest stuff in the dataset [[Pessimists who were really not thinking said things like the model echoed the average of the training set which was obviously not true since GPT-3.5-turbo was already smarter than the average voice in the training set]] but no smarter. There was a strong belief we needed to find the next big thing in AI.

There was also a belief we were limited by data. In the words of [Ilya Sutskever at NeurIPS 2024](https://youtu.be/bafYZGklSQg?t=477) (7 months after he left OpenAI but I imagine still representative of philosophy there).

> Pre-training as we know it will unquestionably end.

Instead attention moved to different things: modalities like voice (Remember the 4o demos?), Imagegen (Remember the Ghibli moment?), Agents (which really didn't work until Sonnet 3.6), Video gen (remember SORA?), Group chats (remember openai group chats?). OpenAI was still trying to push the frontier of intelligence but it appears almost exclusively through post training and reasoning models. Which seem now to have been the right next big thing. But Ilya was wrong about the last big thing being over.
