/* Journal as a conversation: Romo and WALL-E talk, the arm's own lines are WALL-E's voice. Pure functions, no DOM.
   Runs in the page (window.WallEChat) and under node (module.exports) for the tests. */
(function (root) {
  'use strict';
  const MAX_MESSAGES = 500;
  const SHAPES = {ETOILE: 'étoile', ROND: 'rond', HEXAGONE: 'hexagone', TRIANGLE: 'triangle'};
  const ARTICLE = {ETOILE: 'une étoile', ROND: 'un rond', HEXAGONE: 'un hexagone', TRIANGLE: 'un triangle'};
  const num = value => String(value ?? '?').trim();

  // `from` is who sent the wire message: the same word can mean two things (RESERVE_ZONE, ZONE_OK).
  function speak(message, from) {
    const [word, ...args] = message.split(',').map(part => part.trim());
    const shape = SHAPES[args[0]] || args[0];
    const romo = from === 'romo';
    switch (word) {
      case 'ROMO_ONLINE': return 'Je suis en ligne.';
      case 'IA_ONLINE': return 'Moi aussi, je suis en ligne.';
      case 'START': return 'On démarre.';
      case 'START_OK': return 'Parfait, je suis prêt.';
      case 'DEMANDE': return `Je voudrais ${ARTICLE[args[0]] || args[0] || 'une pièce'}.`;
      case 'RESERVE_ZONE': return romo ? 'Je réserve la zone d’échange.' : 'J’ai la pièce : je te réserve la zone.';
      case 'FORME_ABSENTE': return 'Je n’ai pas cette forme sur le tapis.';
      case 'ZONE_OK': return romo ? 'D’accord pour la zone.' : 'Zone d’accord : je prépare la pièce.';
      case 'FORME_PRESENTE': return `La pièce (${shape}) est posée : X ${num(args[1])} · Y ${num(args[2])} · ${num(args[3])}°.`;
      case 'ZONE_LIBRE': return 'J’ai fini, la zone est libre.';
      case 'ACK': return 'Bien reçu.';
      case 'PIECE_NON_DETECTEE': return `Je ne trouve pas ${ARTICLE[args[0]] || 'la pièce'} à cet endroit.`;
      case 'STOP': return 'Stop, j’arrête l’échange.';
      case 'STOP_OK': return 'Stop reçu.';
      case 'ABANDON_IA': return 'Je dois abandonner : défaut de mon côté.';
      default: return null;
    }
  }

  // One journal line is "HH:MM:SS  text" (the arm's own lines) or "... Romo : reçu : MSG@" (the dialogue).
  function parseLine(line) {
    const match = /^(\d{2}:\d{2}:\d{2})\s{2}(.*)$/s.exec(String(line));
    const time = match ? match[1] : '';
    const text = (match ? match[2] : String(line)).trim();
    const wire = /^Romo : (reçu|envoyé) : (.+?)@?$/.exec(text);
    if (wire) {
      const from = wire[1] === 'reçu' ? 'romo' : 'walle';
      const said = speak(wire[2], from);
      return Object.freeze({time, speaker: from, kind: 'wire', text: said ?? `(message inconnu) ${wire[2]}`, raw: wire[2] + '@'});
    }
    if (/^Romo( automatique)? :/.test(text)) return Object.freeze({time, speaker: 'system', kind: 'note', text: text.replace(/^Romo( automatique)? : /, ''), raw: text});
    return Object.freeze({time, speaker: 'walle', kind: 'log', text, raw: text});
  }

  function buildMessages(lines) {
    return Object.freeze((lines || []).slice(-MAX_MESSAGES).map(parseLine));
  }

  const api = Object.freeze({MAX_MESSAGES, parseLine, buildMessages, speak});
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.WallEChat = api;
})(typeof window !== 'undefined' ? window : globalThis);
