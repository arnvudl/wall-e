// Run by tests/robot_control/test_ui.py with node: the journal lines become a conversation between Romo and WALL-E.
const assert = require('assert');
const chat = require('../../robot_control/ui/chat.js');

let m = chat.parseLine('12:00:01  Romo : reçu : DEMANDE,ETOILE@');
assert.deepStrictEqual([m.speaker, m.kind, m.text, m.raw, m.time], ['romo', 'wire', 'Je voudrais une étoile.', 'DEMANDE,ETOILE@', '12:00:01']);
m = chat.parseLine('12:00:02  Romo : envoyé : RESERVE_ZONE@');
assert.strictEqual(m.speaker, 'walle'); assert.match(m.text, /réserve la zone/);
assert.notStrictEqual(chat.parseLine('x  Romo : reçu : RESERVE_ZONE@').text, m.text);          // same word, other sender
m = chat.parseLine('12:00:03  Romo : envoyé : FORME_PRESENTE,ETOILE,50,48,12@');
assert.match(m.text, /étoile.*X 50 · Y 48 · 12°/);
m = chat.parseLine('12:00:04  Romo : reçu : BLABLA,1@');
assert.strictEqual(m.text, '(message inconnu) BLABLA,1');                                        // unknown: shown raw, never hidden
m = chat.parseLine('12:00:05  Romo : liaison rompue : timeout');
assert.deepStrictEqual([m.speaker, m.kind], ['system', 'note']);
m = chat.parseLine('12:00:06  Pièce 3 déposée.');
assert.deepStrictEqual([m.speaker, m.kind, m.text], ['walle', 'log', 'Pièce 3 déposée.']);
assert.strictEqual(chat.parseLine('sans heure').time, '');
assert.ok(Object.isFrozen(m) && Object.isFrozen(chat.buildMessages([])));                       // immutable
assert.strictEqual(chat.buildMessages([]).length, 0);
const many = Array.from({length: 1200}, (_, i) => `00:00:00  ligne ${i}`);
const kept = chat.buildMessages(many);
assert.strictEqual(kept.length, 500); assert.strictEqual(kept[499].text, 'ligne 1199');          // the 500 newest
console.log('ok');
