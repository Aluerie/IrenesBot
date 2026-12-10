# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Common English words that viewers may not use as 7TV emote aliases (unless the channel allows)."""

from __future__ import annotations

__all__ = ("COMMON_WORDS",)

# fmt: off
"""
Common Words
------------
* taken and edited from https://github.com/FrankerFaceZ/Add-Ons/blob/master/src/no-bad-emotes/common.json
* Removed: boat
* Added: color
* You can use ``pprint`` to print the list in a shortened way:

.. code-block:: alpha.py

    import pprint
    from ext.public.seven_tv.common_words import COMMON_WORDS
    pprint.pprint(tuple(COMMON_WORDS), width=120, compact=True)
"""
COMMON_WORDS = frozenset((
'weigh', 'instead', 'cover', 'five', 'politic', 'telephone', 'real', 'otherwise', 'pain', 'rather', 'waste', 'do',
 'once', 'near', 'die', 'ought', 'serious', 'percent', 'unless', 'wash', 'collect', 'rid', 'video', 'scared', 'car',
 'parent', 'believe', 'old', 'operate', 'pass', 'smoke', 'warm', 'want', 'first', 'east', 'test', 'lead', 'so', 'thing',
 'mother', 'village', 'home', 'suit', 'city', 'hand', 'score', 'see', 'employ', 'enjoy', 'achieve', 'hello', 'welcome',
 'each', 'over', 'yellow', 'clean', 'case', 'blue', 'already', 'idiot', 'leg', 'lord', 'ant', 'doubt', 'hour', 'enter',
 'every', 'present', 'beat', 'round', 'letter', 'sneak', 'run', 'result', 'than', 'contact', 'spell', 'start', 'bed',
 'horse', 'window', 'although', 'america', 'grant', 'long', 'say', 'set', 'quality', 'number', 'drop', 'chair', 'ten',
 'evening', 'orange', 'sign', 'wonder', 'authority', 'side', 'ground', 'thank', 'intro', 'bottom', 'maybe', 'receive',
 'motion', 'refer', 'why', 'bother', 'honest', 'price', 'community', 'mile', 'ring', 'sit', 'guess', 'money', 'note',
 'thirty', 'trouble', 'admit', 'match', 'affect', 'paper', 'safe', 'positive', 'report', 'into', 'new', 'drive',
 'fortune', 'hi', 'continue', 'if', 'street', 'friday', 'either', 'invest', 'eleven', 'lunch', 'big', 'recent', 'make',
 'involve', 'sale', 'usual', 'surprise', 'tonight', 'be', 'sex', 'end', 'therefore', 'commit', 'draw', 'because',
 'meow', 'put', 'simple', 'twelve', 'bank', 'dad', 'consult', 'throw', 'budget', 'one', 'then', 'choice', 'out', 'or',
 'fun', 'value', 'argue', 'attend', 'behind', 'child', 'definite', 'mention', 'sleep', 'question', 'improve', 'favour',
 'moderator', 'dog', 'wait', 'voices', 'sister', 'waiting', 'reduce', 'cheap', 'light', 'flat', 'game', 'decision',
 'laugh', 'agree', 'minister', 'matter', 'during', 'to', 'europe', 'exist', 'relation', 'cross', 'process', 'time',
 'heavy', 'radio', 'check', 'hell', 'mitosis', 'remember', 'visit', 'join', 'aware', 'yet', 'proper', 'role',
 'function', 'away', 'paint', 'quick', 'paragraph', 'sheet', 'sneaking', 'farm', 'far', 'whether', 'off', 'scotland',
 'trade', 'necessary', 'document', 'agent', 'quite', 'walking', 'find', 'appropriate', 'environment', 'lose', 'need',
 'bill', 'should', 'week', 'air', 'voice', 'shall', 'meaning', 'non', 'reacting', 'own', 'history', 'maw',
 'responsible', 'early', 'ago', 'limit', 'black', 'pretty', 'low', 'order', 'tea', 'beauty', 'business', 'grand',
 'none', 'staff', 'advertise', 'classic', 'form', 'wife', 'current', 'couple', 'pull', 'structure', 'morning', 'actual',
 'feed', 'comment', 'else', 'road', 'since', 'two', 'flash', 'vote', 'proceed', 'stay', 'extra', 'catch', 'union',
 'great', 'may', 'mark', 'hit', 'clear', 'sick', 'today', 'term', 'secretary', 'town', 'friend', 'evidence', 'bottle',
 'father', 'propose', 'poor', 'brother', 'deal', 'middle', 'call', 'stupid', 'protect', 'per', 'park', 'shoe',
 'suggest', 'company', 'pack', 'regard', 'seat', 'little', 'resource', 'think', 'must', 'hair', 'science', 'cake',
 'any', 'fall', 'doctor', 'space', 'flirt', 'sound', 'degree', 'left', 'alright', 'moment', 'with', 'plus', 'shop',
 'down', 'brief', 'card', 'general', 'buy', 'man', 'mind', 'save', 'supply', 'reason', 'project', 'full', 'count',
 'dress', 'wee', 'day', 'switch', 'word', 'gas', 'quid', 'level', 'person', 'look', 'inform', 'mod', 'glass', 'girl',
 'class', 'act', 'night', 'settle', 'conch', 'worse', 'equal', 'move', 'print', 'world', 'could', 'depend', 'large',
 'as', 'listening', 'load', 'tree', 'strong', 'listen', 'bad', 'ever', 'sense', 'heart', 'germany', 'television',
 'policy', 'change', 'wide', 'blood', 'angry', 'church', 'except', 'wall', 'ok', 'way', 'post', 'flashback', 'base',
 'university', 'very', 'wow', 'share', 'for', 'fight', 'learn', 'react', 'about', 'power', 'rate', 'effect', 'benefit',
 'news', 'send', 'type', 'allow', 'teach', 'bear', 'talk', 'tape', 'door', 'yes', 'life', 'separate', 'sing', 'water',
 'nation', 'come', 'include', 'princess', 'break', 'white', 'it', 'kid', 'study', 'subject', 'realize', 'part', 'small',
 'million', 'figure', 'key', 'original', 'jesus', 'even', 'team', 'without', 'picture', 'cut', 'still', 'up', 'common',
 'elect', 'mean', 'explain', 'prince', 'issue', 'situate', 'toward', 'high', 'sorry', 'difficult', 'minute', 'pence',
 'centre', 'happy', 'hard', 'color', 'tomorrow', 'lot', 'binoculars', 'second', 'available', 'transport', 'until',
 'bus', 'six', 'might', 'three', 'not', 'apply', 'meet', 'social', 'represent', 'income', 'easy', 'young', 'expect',
 'last', 'amount', 'local', 'fact', 'cat', 'oppose', 'district', 'due', 'hospital', 'absolute', 'ball', 'antenna',
 'hundred', 'idea', 'across', 'educate', 'forward', 'introduce', 'nice', 'too', 'against', 'department', 'face',
 'consider', 'board', 'region', 'insure', 'spend', 'step', 'can', 'increase', 'hear', 'hullo', 'marry', 'section',
 'special', 'try', 'machine', 'presume', 'add', 'table', 'exact', 'future', 'music', 'fish', 'okay', 'private', 'raise',
 'woman', 'year', 'right', 'walk', 'dinner', 'school', 'film', 'labour', 'just', 'fire', 'range', 'sun', 'really',
 'discuss', 'late', 'trust', 'four', 'half', 'other', 'lie', 'force', 'dear', 'best', 'month', 'unite', 'watching',
 'apart', 'associate', 'bar', 'boy', 'such', 'art', 'balance', 'begin', 'self', 'electric', 'nature', 'corner',
 'quarter', 'vibe', 'client', 'rail', 'short', 'together', 'important', 'baby', 'occasion', 'detail', 'free', 'south',
 'recording', 'follow', 'london', 'tax', 'luck', 'much', 'ask', 'eye', 'well', 'help', 'build', 'wood', 'choose',
 'modding', 'problem', 'thirteen', 'total', 'pardon', 'by', 'chap', 'english', 'fly', 'care', 'keep', 'back', 'product',
 'warning', 'answer', 'service', 'correct', 'character', 'place', 'charge', 'stuff', 'bet', 'jump', 'imagine', 'read',
 'grow', 'thou', 'upon', 'engine', 'suppose', 'a', 'tell', 'shut', 'show', 'scare', 'normal', 'express', 'govern',
 'fit', 'bag', 'fast', 'quiet', 'member', 'christ', 'fill', 'club', 'give', 'job', 'hack', 'rest', 'some', 'worry',
 'group', 'wage', 'press', 'court', 'support', 'concern', 'egg', 'divide', 'appear', 'people', 'god', 'identify',
 'here', 'compare', 'size', 'perfect', 'britain', 'opportunity', 'stairs', 'touch', 'few', 'arm', 'country', 'plan',
 'committee', 'on', 'watch', 'thursday', 'disbelief', 'account', 'industry', 'let', 'wish', 'blow', 'main', 'seem',
 'turn', 'unit', 'create', 'bloke', 'open', 'have', 'please', 'tie', 'practise', 'probable', 'work', 'summer',
 'research', 'same', 'along', 'sell', 'copy', 'terrible', 'west', 'lay', 'more', 'chicken', 'mrs', 'you', 'lady',
 'assume', 'major', 'finish', 'recognize', 'soon', 'various', 'cook', 'kind', 'practice', 'nine', 'stop', 'shoot',
 'warn', 'county', 'reckon', 'awful', 'knock', 'good', 'yesterday', 'before', 'red', 'chance', 'slow', 'tuesday', 'law',
 'past', 'sure', 'body', 'woof', 'hall', 'file', 'student', 'condition', 'and', 'complete', 'would', 'house', 'almost',
 'odd', 'treat', 'now', 'date', 'pick', 'minus', 'they', 'birth', 'another', 'list', 'whole', 'family', 'many',
 'record', 'will', 'love', 'sir', 'regret', 'age', 'exquisite', 'chairman', 'within', 'compute', 'able', 'food',
 'scheme', 'heat', 'photograph', 'clothe', 'garden', 'point', 'kitchen', 'speak', 'strike', 'at', 'eight', 'name',
 'next', 'danger', 'colour', 'final', 'often', 'what', 'get', 'most', 'arrange', 'all', 'feel', 'never', 'take',
 'under', 'he', 'drink', 'book', 'notes', 'previous', 'lad', 'tend', 'active', 'contract', 'travel', 'claim', 'expense',
 'sudden', 'vibing', 'goodbye', 'dry', 'sunday', 'leave', 'interest', 'hacking', 'ready', 'wear', 'system', 'line',
 'decide', 'society', 'design', 'happen', 'become', 'field', 'describe', 'how', 'dead', 'stage', 'pair', 'secure',
 'standard', 'state', 'fine', 'son', 'twenty', 'pay', 'converse', 'go', 'timeout', 'individual', 'period', 'hot',
 'wind', 'enough', 'indeed', 'straight', 'husband', 'develop', 'sort', 'clock', 'stand', 'christmas', 'offer', 'afford',
 'play', 'observing', 'prepare', 'item', 'measure', 'through', 'programme', 'war', 'respect', 'return', 'appoint',
 'always', 'double', 'cause', 'moderators', 'difference', 'closes', 'who', 'less', 'finance', 'there', 'only', 'of',
 'cent', 'purpose', 'realise', 'apparent', 'story', 'bit', 'busy', 'though', 'while', 'cost', 'however', 'slight',
 'speed', 'page', 'use', 'stick', 'push', 'win', 'around', 'confer', 'obvious', 'where', 'land', 'hang', 'view',
 'inside', 'miss', 'piece', 'kill', 'seven', 'train', 'which', 'mister', 'north', 'france', 'like', 'colleague',
 'holiday', 'top', 'accept', 'single', 'milk', 'council', 'particular', 'true', 'mods', 'cup', 'address', 'king',
 'likely', 'both', 'require', 'she', 'market', 'rule', 'wednesday', 'write', 'organize', 'area', 'experience',
 'succeed', 'understand', 'this', 'further', 'hope', 'encourage', 'economy', 'exercise', 'similar', 'fund', 'example',
 'gaze', 'health', 'guy', 'from', 'head', 'language', 'monday', 'saturday', 'also', 'basis', 'position', 'hate', 'roll',
 'site', 'cold', 'foot', 'bring', 'floor', 'possible', 'direct', 'pound', 'college', 'when', 'deep', 'manage', 'judge',
 'office', 'between', 'station', 'traffic', 'we', 'no', 'hold', 'forget', 'room', 'fair', 'lock', 'perhaps', 'link',
 'pressure', 'produce', 'course', 'serve', 'know', 'strategy', 'brilliant', 'provide', 'bye', 'after', 'the', 'panic',
 'approach', 'eat', 'close', 'control', 'notice', 'excuse', 'again', 'certain', 'live', 'party', 'thousand', 'wrong',
 'but', 'square', 'recommend', 'rise', 'specific', 'yo', 'police', 'public', 'sitting', 'front', 'in', 'especial',
 'box', 'coffee', 'carry', 'green', 'debate', 'worth', 'pension', 'observe', 'fishing', 'afternoon'))
# fmt: on
