"""The ten rounds: every word of the story and every number behind it.

Numbers are shares: 0.06 means up 6%, -0.34 means down 34%.
  news    what already happened to prices when the player chooses ({} = nothing yet)
  after   what the event does next. engine.py adds the wobble, then the steady growth for the time that passes.
  best, worst   the same step if things had gone much better or much worse (for the what if table)

Actions (what a choice does) are plain data, so another version of the game can read them too:
  {"do": "hold"}                                                     change nothing
  {"do": "plan"}                                                     go back to the starting mix
  {"do": "mix", "mix": {...}}                                        set this exact mix
  {"do": "sell", "what": [...], "share": 1.0, "into": "cash"}        sell a share of these
  {"do": "move", "what": "stock", "points": 0.3}                     move 30% of all the money into one thing
  {"do": "use_cash", "what": "market", "share": 0.5}                 spend half of the cash

Words the player sees have no emojis and no dashes or hyphens (tests/test_scenarios.py checks).
All companies, events and numbers are invented.
"""

from __future__ import annotations

from dataclasses import dataclass, field

DISCLAIMER = (
    "This game is for learning only. It is not financial advice. The companies, events and numbers are "
    "invented, no real money is involved, and real markets can behave very differently."
)

COMPANY = "Quillfern"

NAMES = {
    "cash": "Cash and Treasury bills",
    "market": "Whole market fund",
    "sector": "Tech fund",
    "stock": COMPANY,
}
WHAT_IT_IS = {
    "cash": "Money that is safe and ready to use. It earns a little interest.",
    "market": "A tiny piece of thousands of companies in every industry, bought all at once.",
    "sector": "A piece of many companies, but all in one industry: technology.",
    "stock": "One small company that makes smart garden gadgets.",
}


@dataclass(frozen=True)
class Profile:
    name: str
    about: str
    mix: dict[str, float]


PROFILES = {
    "careful": Profile("Careful", "60% cash, 40% whole market fund. Smaller ups and downs.",
                       {"cash": 0.60, "market": 0.40}),
    "balanced": Profile("Balanced", "30% cash, 60% whole market fund, 10% tech fund. A middle path.",
                        {"cash": 0.30, "market": 0.60, "sector": 0.10}),
    "bold": Profile("Bold", f"10% cash, 50% whole market fund, 25% tech fund, 15% {COMPANY}. A bumpy ride.",
                    {"cash": 0.10, "market": 0.50, "sector": 0.25, "stock": 0.15}),
}

RATINGS = {
    "safe": "Safe / Defensive",
    "moderate": "Moderate / Balanced",
    "high": "High Risk",
    "trap": "Likely Trap / Behavioral Pitfall",
}


@dataclass(frozen=True)
class Choice:
    key: str
    label: str
    detail: str
    action: dict
    rating: str  # engine.rate can raise or lower this for what the player owns
    idea: str  # the name of the lesson
    why: str
    why_cash: str = ""  # used instead of `why` when almost everything is in cash after the choice
    needs: dict[str, float] = field(default_factory=dict)
    backup: bool = False


@dataclass(frozen=True)
class Round:
    key: str
    kind: str
    title: str
    story: tuple[str, ...]
    question: str
    news: dict[str, float]
    after: dict[str, float]
    best: dict[str, float]
    worst: dict[str, float]
    what_happened: str
    best_note: str
    base_note: str
    worst_note: str
    choices: tuple[Choice, ...]
    terms: tuple[str, ...]
    cash_rate: float = 0.03  # yearly interest on cash
    sell_fee: float = 0.001  # share of what is sold
    time_note: dict[int, str] = field(default_factory=dict)  # extra line for the 3 or 10 year game


def _moves(market: float, sector: float, stock: float) -> dict[str, float]:
    return {"market": market, "sector": sector, "stock": stock}


PLAN = {"do": "plan"}
HOLD = {"do": "hold"}
SELL_ALL = {"do": "sell", "what": ["market", "sector", "stock"], "share": 1.0, "into": "cash"}
SWAP_NARROW = {"do": "sell", "what": ["sector", "stock"], "share": 1.0, "into": "market"}


def _sixty_forty(why: str, backup: bool = True) -> Choice:
    return Choice(
        "sixty", "Set your mix to 60% whole market fund and 40% cash",
        "Sells or buys whatever is needed to get there.",
        {"do": "mix", "mix": {"market": 0.60, "cash": 0.40}}, "moderate", "Spreading the risk", why, backup=backup)


ROUNDS: tuple[Round, ...] = (
    Round(
        key="tip",
        kind="Where your money goes",
        title="A tip at lunch",
        story=(
            "Your money is in your starting mix. Nothing dramatic has happened yet.",
            f"At lunch, a friend can't stop talking about {COMPANY}, a small company that makes smart garden "
            "gadgets. \"It can only go up,\" they say. \"I put everything in.\"",
        ),
        question="What do you do with your money?",
        news={},
        after=_moves(0.03, 0.04, 0.14),
        best=_moves(0.10, 0.13, 0.45),
        worst=_moves(-0.08, -0.12, -0.45),
        what_happened=f"It was a good stretch for most companies, and an even better one for {COMPANY}.",
        best_note=f"{COMPANY} lands a huge order and its price takes off.",
        base_note="A calm stretch. Most prices rise a little.",
        worst_note=f"{COMPANY} has to recall a gadget. Its price nearly halves while the market dips.",
        choices=(
            Choice("keep", "Keep your starting mix", "No trades and no costs.", HOLD, "moderate",
                   "Having a plan",
                   "You chose a mix that suits you, and one lunch chat is not a reason to change it. A plan made "
                   "when you are calm is easier to follow when things get loud."),
            Choice("spread", "Put 80% in the whole market fund and keep 20% in cash",
                   "One fund that owns thousands of companies.",
                   {"do": "mix", "mix": {"market": 0.80, "cash": 0.20}}, "moderate", "Diversification",
                   "Your money is spread over thousands of companies. If one of them fails, you barely notice. You "
                   "give up the chance of one giant winner, and in return no single company can sink you."),
            Choice("follow", f"Follow the tip: move 50% of your money into {COMPANY}",
                   "Uses your cash first, then your other holdings.",
                   {"do": "move", "what": "stock", "points": 0.50}, "high", "Concentration risk",
                   f"Half of your money now depends on one company. It rose this time, but nothing you knew made that "
                   f"likely. A good result from a risky bet is luck, and luck can teach the wrong lesson. If {COMPANY} "
                   "had halved, a quarter of your money would be gone."),
            Choice("cash", "Move everything to cash", "Nothing can fall. Very little can grow.",
                   SELL_ALL, "safe", "The cost of playing it safe",
                   "Cash will not drop, so it is the right place for money you need soon. Over many years it usually "
                   "grows more slowly than the market, and rising prices in the shops slowly eat into it."),
        ),
        terms=("diversification", "concentration", "fund", "tbill"),
    ),
    Round(
        key="hot",
        kind="How people behave",
        title="Everyone is getting rich but you",
        story=(
            "Tech is all over the news. Prices have shot up, and people who never cared about investing are "
            "sharing screenshots of their gains.",
            "It feels like you are the only one missing out.",
        ),
        question="Do you join in?",
        news=_moves(0.04, 0.16, 0.20),
        after=_moves(0.01, -0.07, -0.09),
        best=_moves(0.07, 0.14, 0.22),
        worst=_moves(-0.06, -0.24, -0.35),
        what_happened="The excitement cooled. Tech gave back part of its gains and the rest of the market barely moved.",
        best_note="The party goes on and tech climbs even higher.",
        base_note="The excitement fades and tech slips back.",
        worst_note="The bubble pops. Tech loses about a quarter of its value.",
        choices=(
            Choice("chase", "Join in: move 30% of your money into the tech fund",
                   "Uses your cash first, then your other holdings.",
                   {"do": "move", "what": "sector", "points": 0.30}, "trap", "Fear of missing out",
                   "You bought because the price had already gone up. That gain belongs to the people who owned it "
                   "before. When everyone is excited, the good news is usually in the price, so there is less left to "
                   "win and more to lose."),
            Choice("plan", "Go back to your starting mix", "Sells some of what grew and tops up what did not.",
                   PLAN, "moderate", "Rebalancing",
                   "Going back to your mix makes you sell a little of what just got expensive and buy a little of what "
                   "did not. It needs no guessing about the future, and it keeps one hot corner from taking over. The "
                   "price is a small fee, and tax on any profit."),
            Choice("hold", "Do nothing", "No trades and no costs.", HOLD, "moderate", "Staying put",
                   "You skipped the rush and paid no fees or tax. One thing to watch: when part of your mix shoots up, "
                   "it becomes a bigger slice, so your risk can grow even if you never touch anything.",
                   why_cash="You skipped the rush. With nearly everything in cash you missed the rise and the slip "
                            "that followed. That is calm, but over many years it is also slow."),
            Choice("steady", "Use half of your cash to buy the whole market fund",
                   "A steady step instead of a leap.",
                   {"do": "use_cash", "what": "market", "share": 0.5}, "moderate", "Investing in steps",
                   "You put money to work without chasing the hottest thing. Buying in steps means you never have to "
                   "find the perfect day. Some steps will be too early and some too late, and that evens out.",
                   needs={"cash": 0.05}),
        ),
        terms=("fomo", "rebalancing", "dca", "taxes"),
    ),
    Round(
        key="tariffs",
        kind="Political news",
        title="New tariffs are announced",
        story=(
            "The government announces new taxes on goods from abroad, called tariffs. The headlines are alarming "
            "and prices drop within hours.",
            f"{COMPANY} buys most of its parts abroad, so its price drops the most.",
        ),
        question="The news is loud. What do you do?",
        news=_moves(-0.06, -0.09, -0.17),
        after=_moves(0.06, 0.07, -0.05),
        best=_moves(0.12, 0.15, 0.12),
        worst=_moves(-0.10, -0.15, -0.35),
        what_happened=(
            "Most companies found ways to cope and their prices recovered. "
            f"{COMPANY} did not: it really does pay more for its parts now, and it earns less on every gadget."),
        best_note="The countries make a deal and the tariffs are dropped.",
        base_note="Most companies adjust. The ones that rely on imported parts stay down.",
        worst_note="Other countries answer with tariffs of their own and trade slows down.",
        choices=(
            Choice("panic", "Sell everything until it blows over", "Moves all of your investments to cash.",
                   SELL_ALL, "trap", "Panic selling",
                   "By the time a headline reaches you, prices have already moved. Selling after the drop locks it in, "
                   "and then you need to be right a second time about when to come back. You were in cash while most "
                   "prices recovered.", needs={"invested": 0.05}),
            Choice("hold", "Do nothing", "No trades and no costs.", HOLD, "moderate", "Headlines and earnings",
                   "A headline moves prices today. What matters later is whether companies earn less money because of "
                   "it. For most of them the change was small, so prices came back. Where the money coming in really "
                   "did change, they did not.",
                   why_cash="With nearly everything in cash, the headline barely touched you. The recovery passed you "
                            "by as well. A headline moves prices today, but what matters later is whether companies "
                            "earn less money because of it."),
            Choice("swap", f"Swap {COMPANY} and the tech fund for the whole market fund",
                   "You stay invested, but spread out.", SWAP_NARROW, "moderate", "Diversification",
                   "You stayed invested and stopped depending on the companies hit hardest. Some businesses in the whole "
                   "market fund are hurt by tariffs and others are helped, so the fund softens the blow.",
                   needs={"narrow": 0.02}),
            Choice("dip", f"{COMPANY} looks cheap: move 25% of your money into it",
                   "Uses your cash first, then your other holdings.",
                   {"do": "move", "what": "stock", "points": 0.25}, "high", "Cheap or just cheaper",
                   f"A lower price is not always a bargain. {COMPANY} fell because its costs went up for real, so it was "
                   "worth less than before. To buy one falling company well, you need to know something the market "
                   "does not."),
            _sixty_forty("You used a scary day to choose a simple, spread out mix, without going all in or all out. "
                         "Some businesses are hurt by tariffs and others are helped, so owning everything softens the blow."),
        ),
        terms=("tariff", "headline", "panic", "diversification"),
    ),
    Round(
        key="earnings",
        kind="Company news",
        title=f"{COMPANY} misses its numbers",
        story=(
            f"{COMPANY} reports that it sold far fewer gadgets than it promised. Its price falls by about a third in "
            "one morning.",
            "The rest of the market hardly notices.",
        ),
        question="One company is in trouble. What now?",
        news=_moves(-0.01, -0.04, -0.34),
        after=_moves(0.02, 0.02, -0.10),
        best=_moves(0.06, 0.07, 0.30),
        worst=_moves(-0.05, -0.08, -0.60),
        what_happened=f"{COMPANY} kept sliding as more bad news came out. The rest of the market carried on as normal.",
        best_note=f"A bigger company offers to buy {COMPANY} and its price jumps.",
        base_note=f"{COMPANY} drifts lower. Everything else moves along.",
        worst_note=f"{COMPANY} runs short of money and loses most of what it had left.",
        choices=(
            Choice("double", f"Double down: move 20% of your money into {COMPANY}",
                   "It has to come back, right? Uses your cash first.",
                   {"do": "move", "what": "stock", "points": 0.20}, "trap", "Doubling down on a loser",
                   "Nothing says a price has to come back. A company does not know or care what you paid for it. Adding "
                   "money to win back a loss makes the bet bigger just when the news is getting worse."),
            Choice("swap", f"Swap your {COMPANY} for the whole market fund", "Takes the loss and spreads what is left.",
                   {"do": "sell", "what": ["stock"], "share": 1.0, "into": "market"}, "moderate", "Letting go of a loss",
                   "Selling at a loss hurts, which is why people put it off. A better question is: if I had this money "
                   "in cash today, would I buy this? If the answer is no, moving on is a sound choice.",
                   needs={"stock": 0.02}),
            Choice("hold", "Do nothing", "No trades and no costs.", HOLD, "moderate", "How big is one mistake",
                   "How much this hurts depends on how much you own. A company that is 5% of your money can lose a third "
                   "and cost you less than 2%. At 50%, the same news costs you a sixth of everything.",
                   why_cash="You were almost all in cash, so this news barely reached you. How much one company can "
                            "hurt depends on how much of it you own."),
            Choice("steady", "Look past it: use a quarter of your cash for the whole market fund",
                   "One small, steady step.",
                   {"do": "use_cash", "what": "market", "share": 0.25}, "moderate", "Investing in steps",
                   "One company's bad day says little about the thousands of others. You kept to a steady habit and did "
                   "not let one loud story set your plan.", needs={"cash": 0.05}),
            _sixty_forty("You chose a mix where one company's bad day hardly matters. That is what spreading out is for."),
        ),
        terms=("earnings", "concentration", "sunk", "paper"),
    ),
    Round(
        key="rates",
        kind="The wider economy",
        title="Interest rates jump",
        story=(
            "Prices in the shops have been rising fast, so the central bank raises interest rates. Borrowing now costs "
            "more for families and for companies.",
            "Investments fall. The good news: cash now earns 4.5% a year instead of 3%.",
        ),
        question="Cash pays more and investments are down. What do you do?",
        news=_moves(-0.08, -0.13, -0.12),
        after=_moves(0.03, -0.04, -0.05),
        best=_moves(0.11, 0.10, 0.15),
        worst=_moves(-0.09, -0.20, -0.28),
        what_happened="The whole market slowly found its feet. Tech stayed weak, because its big profits are still years away.",
        best_note="Prices in the shops calm down quickly and rates come back down.",
        base_note="Rates stay up for a while. The market grows slowly and tech lags behind.",
        worst_note="Rates go up again and again, and companies start cutting jobs.",
        choices=(
            Choice("half", "Move half of your investments to cash", "Earn the higher interest and take less risk.",
                   {"do": "sell", "what": ["market", "sector", "stock"], "share": 0.5, "into": "cash"}, "safe",
                   "Safety has a price",
                   "Cash pays more now, and your ups and downs got smaller. The catch is that you sold after the fall, so "
                   "part of the loss is locked in, and less of your money is there for a recovery. This makes sense for "
                   "money you need soon.", needs={"invested": 0.05}),
            Choice("steady", "Buy in steps: use a third of your cash for the whole market fund",
                   "A bit now, and the rest stays safe.",
                   {"do": "use_cash", "what": "market", "share": 1 / 3}, "moderate", "Dollar cost averaging",
                   "Nobody rings a bell at the lowest price. Buying in steps gets you some shares while they are cheaper "
                   "and leaves you cash if they get cheaper still. Meanwhile, that cash earns more than before.",
                   needs={"cash": 0.05}),
            Choice("hold", "Do nothing", "No trades and no costs.", HOLD, "moderate", "Riding it out",
                   "Higher rates make every investment worth a little less today, because safe cash is now a stronger "
                   "rival. For a mix that is spread out, that is usually a bump and not the end of the road.",
                   why_cash="Your cash quietly started to earn more. That is the upside of higher rates. The question "
                            "to keep asking is what this money is for, and when you will need it."),
            Choice("bounce", "Bet on a quick bounce: move 30% of your money into the tech fund",
                   "It fell a lot, so it could rise a lot.",
                   {"do": "move", "what": "sector", "points": 0.30}, "high", "Betting on one industry",
                   "Tech companies often promise big profits far in the future. When rates rise, money that arrives in ten "
                   "years is worth less today, so tech gets hit harder and can stay down for longer. A big fall does not "
                   "mean a quick bounce."),
        ),
        terms=("rates", "dca", "tbill", "volatility"),
        cash_rate=0.045,
        time_note={
            3: "In a 3 year game, cash is a stronger choice than it looks. There is less time to make up for a fall.",
            10: "In a 10 year game, a fall like this is one bad stretch among many. Time is on your side.",
        },
    ),
    Round(
        key="crash",
        kind="Market shock",
        title="The tech crash",
        story=(
            "It turns out many tech companies promised far more than they could earn. The tech fund loses about a third "
            "of its value, and it drags everything else down with it.",
            "Your screen is red. People on the news say it could get much worse.",
        ),
        question="This is the hard one. What do you do?",
        news=_moves(-0.16, -0.34, -0.30),
        after=_moves(0.12, 0.06, 0.03),
        best=_moves(0.20, 0.25, 0.35),
        worst=_moves(-0.12, -0.25, -0.40),
        what_happened="The selling wore itself out and prices began to climb back. The whole market recovered faster than tech.",
        best_note="Prices bounce back almost as fast as they fell.",
        base_note="A slow, uneven recovery begins, before most people believe in it.",
        worst_note="The crash goes on and prices fall much further before they turn.",
        choices=(
            Choice("panic", "Sell everything before it gets worse", "Moves all of your investments to cash.",
                   SELL_ALL, "trap", "Panic selling",
                   "Selling felt safe, but it turned a loss on paper into a real one. Some of the best days for prices come "
                   "right after the worst ones, while the news is still bad. People who sell in a crash often buy back "
                   "later at higher prices.", needs={"invested": 0.05}),
            Choice("hold", "Do nothing, and stop checking the price", "No trades and no costs.",
                   HOLD, "moderate", "Paper losses",
                   "Until you sell, a loss is only on paper. A mix that is spread out has a good chance to recover, because "
                   "it owns the companies that make it through. One company or one industry has no such promise.",
                   why_cash="Your cash did its job: it did not fall. The hard part comes next, because prices often start "
                            "to recover long before it feels safe to go back in."),
            Choice("plan", "Go back to your starting mix", "Uses safer money to buy what fell.",
                   PLAN, "moderate", "Rebalancing",
                   "Your starting mix told you to buy after prices fell, just when it felt worst. That is the point of a "
                   "plan: it decides for you when you are scared. It only works if you had something safe to buy with."),
            Choice("all_in", "Put everything into the tech fund while it is cheap", "All of your money, one industry.",
                   {"do": "mix", "mix": {"sector": 1.0}}, "high", "Concentration risk",
                   "You may be right that it recovers, but you bet everything on when. After a fall of a third, an "
                   "investment has to rise by half just to get back to where it was. If tech had kept falling, you would "
                   "have had nothing left to help you."),
        ),
        terms=("drawdown", "paper", "rebalancing", "sequence"),
        cash_rate=0.045,
        time_note={
            3: "In a 3 year game, a crash this late is serious. Money you need soon has little time to recover.",
            10: "In a 10 year game, you still have about four years left. A crash early on hurts less than one near the end.",
        },
    ),
    Round(
        key="crunch",
        kind="Market shock",
        title="Nobody is buying",
        story=(
            "A big lender fails. Suddenly everyone wants cash at the same time, and there are far more sellers than "
            "buyers. Good and bad investments fall together.",
            "If you sell now, you have to accept a poor price: selling costs 3% instead of the usual 0.1%.",
        ),
        question="Cash is hard to get. What do you do?",
        news=_moves(-0.12, -0.15, -0.20),
        after=_moves(0.13, 0.12, 0.08),
        best=_moves(0.20, 0.22, 0.30),
        worst=_moves(-0.15, -0.22, -0.45),
        what_happened="The central bank stepped in, lenders started lending again, and buyers came back.",
        best_note="Help arrives fast and prices jump back.",
        base_note="It takes a while, but lending starts again and prices recover.",
        worst_note="More lenders fail and prices drop again.",
        choices=(
            Choice("exit", "Get out at any price: sell everything", "Pays the 3% cost on all of it.",
                   SELL_ALL, "trap", "Selling when nobody is buying",
                   "You sold at the worst moment and paid extra to do it. Prices fell because people needed cash in a "
                   "hurry, not because every company had become worse. People who could wait got a better price.",
                   needs={"invested": 0.05}),
            Choice("hold", "Wait it out", "No trades and no costs.", HOLD, "moderate", "Not having to sell",
                   "The only people who really lose in a cash crunch are the ones who have to sell. You did not have to, so "
                   "you could wait for the buyers to come back.",
                   why_cash="You had the one thing everyone else was missing. Cash let you stay calm, though it missed the "
                            "recovery."),
            Choice("cushion", "Use half of your cash to buy the whole market fund", "Buying still costs just 0.1%.",
                   {"do": "use_cash", "what": "market", "share": 0.5}, "moderate", "What a cash cushion is for",
                   "Cash looks boring until it is the only thing people want. Yours let you buy good companies from people "
                   "who had to sell, and you kept half of it in case things got worse.", needs={"cash": 0.05}),
            Choice("swap", f"Swap {COMPANY} and the tech fund for the whole market fund",
                   "Spreads your money out, at a high cost.", SWAP_NARROW, "moderate", "Right idea, costly moment",
                   "Spreading out is a good idea, but you paid 3% to do it in the middle of a crunch. Good changes are "
                   "cheaper to make on a calm day.", needs={"narrow": 0.02}),
            _sixty_forty("You picked a sound mix. If you had to sell to get there, you paid a high price for it, because "
                         "good changes are cheaper to make on a calm day."),
        ),
        terms=("liquidity", "cushion", "fees", "sequence"),
        cash_rate=0.045,
        sell_fee=0.03,
        time_note={
            3: "In a 3 year game, two big falls so close together show why money you need soon should not all be invested.",
            10: "In a 10 year game, waiting is something you can afford. That is an advantage in itself.",
        },
    ),
    Round(
        key="regulators",
        kind="Political news",
        title="Regulators open a case",
        story=(
            "The government starts looking into whether the biggest tech companies play fair. It could end in a small fine, "
            "or in new rules that change how they earn money.",
            "Nobody knows which, and it may take years to find out. Tech prices fall right away.",
        ),
        question="One industry is under a cloud. What do you do?",
        news=_moves(-0.03, -0.13, -0.06),
        after=_moves(0.05, -0.03, 0.06),
        best=_moves(0.10, 0.14, 0.20),
        worst=_moves(-0.08, -0.25, -0.30),
        what_happened="The case dragged on. Tech drifted while the rest of the market moved ahead.",
        best_note="The case ends with a small fine and tech prices jump.",
        base_note="Nothing is decided. Tech drifts and other industries grow.",
        worst_note="Strict new rules cut deep into what tech companies earn.",
        choices=(
            Choice("fear", "Buy the fear: move 30% of your money into the tech fund",
                   "Uses your cash first, then your other holdings.",
                   {"do": "move", "what": "sector", "points": 0.30}, "high", "Betting on a ruling",
                   "This is a bet on what a few officials will decide. Everyone else can see the same news, so the price "
                   "already includes the usual guesses. Being early and being wrong can feel the same for years."),
            Choice("swap", "Swap the tech fund for the whole market fund", "You keep some tech inside the bigger fund.",
                   {"do": "sell", "what": ["sector"], "share": 1.0, "into": "market"}, "moderate", "Diversification",
                   "A rule for one industry can hurt every company in it at the same time. The whole market fund still owns "
                   "tech, so you did not walk away from it. You only stopped betting extra on it.",
                   needs={"sector": 0.02}),
            Choice("hold", "Do nothing", "No trades and no costs.", HOLD, "moderate", "Living with not knowing",
                   "Court cases and rules take a long time, and guessing the end is hard. If one industry is only a small "
                   "part of your mix, not knowing is something you can live with.",
                   why_cash="A case against tech companies can't hurt money that isn't in them. It also can't grow with the "
                            "rest of the market."),
            _sixty_forty("Your money now sits in the whole market and in cash, so one ruling about one industry can't do much "
                         "damage. If you sold at a profit, the tax was the price of getting there.", backup=False),
        ),
        terms=("regulation", "headline", "diversification", "taxes"),
        cash_rate=0.04,
    ),
    Round(
        key="election",
        kind="Political news",
        title="Election week",
        story=(
            "A close election is days away. Experts on every channel are sure about what will happen to prices, and they all "
            "say something different.",
            "Prices jump up and down every day.",
        ),
        question="Do you make a move before the result?",
        news=_moves(-0.04, -0.05, -0.06),
        after=_moves(0.08, 0.05, 0.07),
        best=_moves(0.13, 0.16, 0.25),
        worst=_moves(-0.10, -0.17, -0.30),
        what_happened="The votes were counted, the guessing stopped, and prices rose. Knowing the result mattered more than who won.",
        best_note="A clear result and calm speeches lift nearly everything.",
        base_note="The guessing ends and prices settle higher.",
        worst_note="The result is fought over for months and people hold back.",
        choices=(
            Choice("wait", "Sell everything until the votes are counted", "Moves all of your investments to cash.",
                   SELL_ALL, "trap", "Timing the market",
                   "Waiting for things to feel certain sounds wise, but prices move the moment the doubt lifts. By then it is "
                   "too late to get back in at the old price. You also paid fees, and tax on any profit, for the wait.",
                   needs={"invested": 0.05}),
            Choice("hold", "Do nothing", "No trades and no costs.", HOLD, "moderate", "Tuning out the noise",
                   "Over the years, markets have grown under all kinds of governments. What companies earn over time matters "
                   "more than who wins one vote, so you did not need to guess.",
                   why_cash="You sat out the noise, and the rise that came after it. In cash, both pass you by."),
            Choice("winner", "Bet on the winner: move 40% of your money into the tech fund",
                   "One party says it will help tech.",
                   {"do": "move", "what": "sector", "points": 0.40}, "high", "Two guesses in one",
                   "To win this bet you have to guess who wins, and also how prices will react. Promises made before a vote "
                   "often change, and prices often do the opposite of what experts say."),
            Choice("plan", "Go back to your starting mix", "Sells some of what is high and tops up what is low.",
                   PLAN, "moderate", "Rebalancing",
                   "You used a noisy week to tidy up, not to guess. Your mix is back to the level of risk you picked "
                   "at the start."),
        ),
        terms=("timing", "volatility", "rebalancing", "headline"),
        cash_rate=0.035,
    ),
    Round(
        key="finish",
        kind="Where your money goes",
        title="The finish line",
        story=(
            "This is the last round. When it ends, you plan to use this money for something you care about.",
            "Nothing special is in the news. Then again, there was nothing in the news before the last crash either.",
        ),
        question="How do you want to finish?",
        news={},
        after=_moves(-0.04, -0.09, -0.15),
        best=_moves(0.12, 0.16, 0.50),
        worst=_moves(-0.25, -0.38, -0.65),
        what_happened="Everything went along as usual, and then prices slipped right at the end. No big reason, just bad timing.",
        best_note="One last climb right before you need the money.",
        base_note="A small dip at an awkward moment.",
        worst_note="Another crash, with no time left to wait for the recovery.",
        choices=(
            Choice("calm", "Lower the risk: half whole market fund, half cash",
                   "Protects part of what you have.",
                   {"do": "mix", "mix": {"market": 0.50, "cash": 0.50}}, "safe", "Sequence of returns risk",
                   "The order of good and bad years matters most when you are about to use the money. A fall near the end "
                   "leaves no time to recover, so many people take less risk as the date gets closer."),
            Choice("hold", "Do nothing", "No trades and no costs.", HOLD, "moderate", "Sequence of returns risk",
                   "Staying put got you this far. At the end, though, a fall counts for more than it did at the start, "
                   "because there is no next round to win it back.",
                   why_cash="With most of your money in cash, a dip at the finish line can't hurt much. At the end, that is "
                            "worth a lot."),
            Choice("plan", "Go back to your starting mix", "Resets the level of risk you chose.",
                   PLAN, "moderate", "Rebalancing",
                   "Your starting mix fitted the start of the journey. With the finish line this close, it is worth asking "
                   "if it still does. Many people keep more in cash by now."),
            Choice("swing", f"One last big swing: move 50% of your money into {COMPANY}",
                   "Go out with a bang. Uses your cash first.",
                   {"do": "move", "what": "stock", "points": 0.50}, "trap", "Swinging for the fences",
                   "When people feel behind, they often take their biggest risk at the very end, when a loss can't be "
                   "repaired. When people feel ahead, they do it because winning feels easy. Either way, one company now "
                   "decides how the whole game ends."),
        ),
        terms=("sequence", "concentration", "cushion", "benchmark"),
        cash_rate=0.035,
        time_note={
            3: "In a 3 year game, the end was always close. That is why short plans usually hold more cash.",
            10: "Even a 10 year plan becomes a short one in its last year.",
        },
    ),
)

ROUND_BY_KEY = {r.key: r for r in ROUNDS}


# ---------- Glossary ("Why this term matters") ----------


@dataclass(frozen=True)
class Term:
    name: str
    meaning: str
    matters: str


TERMS = {
    "fund": Term("Fund", "A basket of many investments that you buy as one thing. An index fund or ETF simply copies a "
                 "whole market.", "You can own thousands of companies in one step, for a very small yearly fee."),
    "diversification": Term("Diversification", "Spreading your money over many different things.",
                            "When one of them fails, the others carry you. It is the closest thing to a free lunch in investing."),
    "concentration": Term("Concentration risk", "Having a lot of your money in one company or one industry.",
                          "One piece of bad news can then undo years of progress."),
    "tbill": Term("Treasury bill", "A short loan to the government that pays a little interest.",
                  "It is about as safe as cash and usually pays more than a normal bank account."),
    "fomo": Term("Fear of missing out", "The itch to buy because everyone else seems to be winning.",
                 "It makes people buy when prices are high, right before the excitement fades."),
    "rebalancing": Term("Rebalancing", "Trading a little to get back to the mix you planned.",
                        "It keeps your risk where you wanted it, and it nudges you to sell high and buy low."),
    "dca": Term("Dollar cost averaging", "Putting in the same amount at regular times, whatever the price is.",
                "You never have to guess the perfect day, and it is easier to keep going when prices fall."),
    "taxes": Term("Tax on profits", "When you sell something for more than you paid, part of the profit goes to tax.",
                  "Trading a lot can cost more than people expect. In this game it is 15% of the profit."),
    "tariff": Term("Tariff", "A tax on goods that come from another country.",
                   "It raises costs for companies that buy parts abroad. Others may not feel it at all."),
    "headline": Term("Headlines and earnings", "A headline is today's news. Earnings are the money a company really makes.",
                     "Prices jump on headlines, but over the years they follow earnings."),
    "panic": Term("Panic selling", "Selling because the fall feels unbearable, not because your plan changed.",
                  "It locks in the loss, and people often come back only after prices have recovered."),
    "earnings": Term("Earnings report", "A company's regular report on how much it sold and how much it kept.",
                     "Prices are built on expectations. A company can make money and still fall if people expected more."),
    "sunk": Term("What you already paid", "Money you have spent and can't get back, also called a sunk cost.",
                 "It should not decide what you do next. Ask what is best from today on."),
    "paper": Term("Paper profit or loss", "How much more or less your investments are worth than what you paid. Also called "
                  "unrealized profit or loss.", "It changes every day and only becomes real when you sell."),
    "rates": Term("Interest rates", "The price of borrowing money, steered by the central bank.",
                  "Higher rates make cash more attractive and borrowing harder, so most investments dip."),
    "volatility": Term("Volatility", "How much prices jump around.",
                       "Bigger jumps are harder to sit through, and that is when people make mistakes."),
    "drawdown": Term("Drawdown", "How far something has fallen from its highest point.",
                     "Falls are steeper to climb out of than they look. After losing half, you need to double to get back."),
    "sequence": Term("Sequence of returns risk", "The danger that the bad years come at the wrong time.",
                     "A crash early on can be waited out. A crash right before you need the money can't."),
    "liquidity": Term("Liquidity", "How easily you can turn something into cash without losing value.",
                      "In a panic, buyers disappear. Anyone who has to sell gets a poor price."),
    "cushion": Term("Cash cushion", "Money kept safe for surprises and for bills that are coming up.",
                    "It keeps you from having to sell your investments at a bad moment."),
    "fees": Term("Fees", "What you pay to trade, and what a fund keeps every year.",
                 "Small amounts add up over many years, and you pay them whether you win or lose."),
    "regulation": Term("Regulation", "Rules the government sets for companies.",
                       "A new rule can change how a whole industry earns money, all at once."),
    "timing": Term("Timing the market", "Trying to sell before a fall and buy before a rise.",
                   "You have to be right twice. Missing just a few of the best days can cost a lot."),
    "benchmark": Term("Benchmark", "Something simple to compare yourself with.",
                      "If doing nothing with one broad fund would have done better, all the extra work did not pay."),
}
