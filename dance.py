"""How the animals dance: a few moves, each for eight beats, all on the beat. No Qt here."""
import math
import random

PHRASE = 8                 # beats before the next move
NOD, SWAY, HOP, WAVE, STEPS, CHEER = "nod", "sway", "hop", "wave", "steps", "cheer"
STEP = 13.0                # pixels sideways per beat
HIGH = 11.0                # pixels of a hop, more or less with the mood
CALM, LIVELY = 0.4, 0.6    # below and above, of 0..1
# how often each is danced to something calm, in between, and lively
TASTE = {NOD: (3, 0, 0), SWAY: (4, 2, 0), WAVE: (2, 2, 1), STEPS: (0, 2, 2), HOP: (0, 2, 3), CHEER: (0, 1, 3)}


class Dance:
    def init_dance(self):
        self.move, self.since = NOD, 0     # since: beats in this move

    def start_dance(self):
        self.move, self.since = NOD, 0     # first it only listens
        self.enter("dance", random.uniform(16, 32))

    @property
    def lively(self):
        """0..1. Major or minor is too much of a guess to count for more than this."""
        mood = self.beat[3] if self.beat and len(self.beat) > 3 else None
        return max(0.0, min(1.0, mood[0] + 0.05 * mood[1])) if mood else 0.5

    @property
    def mood_name(self):
        return "آروم" if self.lively < CALM else "پرانرژی" if self.lively > LIVELY else "معمولی"

    def _dance_beat(self):
        """One more beat."""
        self.since += 1
        if self.since >= PHRASE:
            self.since = 0
            mood = (self.lively >= CALM) + (self.lively > LIVELY)
            moves = [m for m in TASTE if m != self.move and TASTE[m][mood]]
            self.move = random.choices(moves, [TASTE[m][mood] for m in moves])[0]
        if self.move == STEPS and self.since % 4 == 0 or self.move == HOP and self.since % 2 == 0 or self.move == NOD and self.since == 0:
            self.facing = -self.facing

    @property
    def twirling(self):
        """The last two beats of a cheer, once around on each."""
        return self.move == CHEER and self.since >= PHRASE - 2

    def _dance_step(self, dt):
        """Three steps to one side and a rest, then back; never off the ledge."""
        if not self.beat or self.move != STEPS or self.since % 4 == 3:
            return
        p = self.w.ledge(self.ledge, self.x)
        if p:
            x = self.x + self.facing * STEP * dt / self.beat[2]
            if p.x0 + 14 <= x <= p.x1 - 14:
                self.x = x

    def _dance_lift(self):
        """As Play.lift."""
        if not self.beat:
            return 0.0, 0.0
        phase = self.beat[1]
        if self.move == HOP or self.twirling:              # on the ground exactly on the beat
            return HIGH * (0.6 + 0.8 * self.lively) * math.sin(math.pi * phase), 0.0
        if self.move == SWAY:                              # leaning furthest on the beat, to the other side each time
            slow = 2 if self.lively < CALM else 1          # to calm music one way takes two beats
            return 0.0, 10 * math.cos(math.pi * (self.beats % (2 * slow) + phase) / slow)
        return 0.0, 0.0

    def _dance_look(self, bob):
        """pose, eyes, frame, bob, facing"""
        phase, move, facing = self.beat[1], self.move, self.facing
        half = self.beats * 2 + (phase >= 0.5)
        calm = self.lively < CALM
        eyes = "happy" if self.beats // 8 % 2 and not calm else "closed"
        if self.twirling:
            return "cheer", "happy", 2, 0, facing if phase < 0.5 else -facing
        if move == CHEER:                                  # both paws up on the beat
            return "cheer", "happy", 2 if phase < 0.5 else 3, min(bob, 1), facing
        if move == WAVE:                                   # one paw, then the other
            return "cheer", eyes, self.beats // (2 if calm else 1) % 2, min(bob, 1), facing
        if move == STEPS:
            return "walk", "happy", half if self.since % 4 < 3 else 0, bob, facing
        if move == HOP:
            return "sit", "happy", self.beats, 0 if 0.2 < phase < 0.8 else 1, facing
        return "sit", eyes, self.beats, 0 if move == SWAY else bob, facing
