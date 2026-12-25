export type DiscussionTopic = { id: string; title: string; field: string; minutes: number };

export type DiscussionPerson = { candidateId: string; name: string; jobTitle: string };

export type DiscussionSetup = {
  topics: DiscussionTopic[];
  /** Everyone who can be added. */
  people: DiscussionPerson[];
  /** Candidate IDs already chosen for this discussion. */
  chosenIds: string[];
  scoringPoints: string[];
};

export type DiscussionLink = { url: string };
