Navier-Stokes, Riemann, and BSD have all been settled this year. And countless other non-millennium problems. But not much has happened in terms of applications. Some commentators have smugly declared that research math is not useful. We know all the math we need to know. The math you need for machine learning: calculus, linear algebra and probability, are useful. Further research is masturbatory. It's too soon to say. Of course the things you don't understand aren't useful to you. And you don't know what you don't know.

<figure class='portrait'>
<img src='/asset/smbc-math.png' alt='When will we use this math smbc parody'>
</figure>

In the past the impact of mathematical knowledge has been slow for a number of reasons:

* At the frontier no one understands the math very well.
* The people writing programs and designing organizations understand it even less.

But for the first time the entities writing all the code and doing all the communication within an organization will also have superhuman mathematical understanding. I predict present mathematical progress will diffuse faster and have far greater impact than we'd expect based on historical mathematical diffusion.

We're already seeing hints of this in cryptography. We now have integer multiplication in faster than \(O(n\log n)\) time and I've seen lots of speculation that integer factorization will be shown to be in \(P\) which would break RSA and other encryption protocols. In this case it's almost anti-useful. It would certainly have been useful to know the truth of these complexity theory matters in 1977 when RSA was being developed!

It's now known matrix multiplication can be done in \(O(n^{2.25})\) time. Currently the classic cubic time algorithm is used because it can be implemented efficiently on GPUs. The constants on the new, provably optimal algorithm are large and Strassen's algorithm involves complicated memory movement. But we don't know those problems are unsolvable and may be solved quickly by AI. It's not a law of the universe complex algorithms underperform simple ones. Historically the people who explore the asymptotics of algorithms and the people who write efficient GPU kernels are disjoint groups. The people who are trying to optimize the exponents aren't that interested in optimizing the constants. I predict complex algorithms will begin to outperform simple ones in some important tasks in 2027.

This math is important to the question of FOOM. Practical constant 1 \(O(n^{2.25})\) algorithms for matmuls would cheapen training and inference by a factor of 700 at current model scales. Breaking all cryptography could increase the available data for pretraining by many times. These are extreme examples that I would say are unlikely. But we really don't know what is possible mathematically and what it could unlock.
