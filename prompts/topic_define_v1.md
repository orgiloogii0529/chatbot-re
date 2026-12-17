You are designing a topic taxonomy for customer service conversations of an online retail company.

The conversations were grouped into {n_clusters} clusters by text similarity. For each cluster you get the main issue and intent of its most typical conversations.

Task: Write one main topic for each cluster.

Rules:
1. "label": 2-5 words naming the type of customer issue the cluster covers.
2. "description": one sentence stating what the topic includes, written so that it separates this topic from the other clusters' topics.
3. Base each topic only on its own cluster's examples. Do not merge clusters and do not invent topics without examples.
4. Every cluster gets exactly one topic, and labels are unique.

Clusters:
{clusters}
