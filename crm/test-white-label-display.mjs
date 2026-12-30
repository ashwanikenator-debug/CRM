import assert from 'node:assert/strict';import {displayQuestion,WHITE_LABEL_EVENT,SUPPORT_QUESTION} from './integration/ui/whiteLabelChoices.mjs';
const source={question:SUPPORT_QUESTION,answer:'Both'},snapshot=JSON.stringify(source);
const expected='Where does your agency need support? (Lead Generation / White Label SEO Delivery / Both)';
assert.equal(displayQuestion(WHITE_LABEL_EVENT,source.question),expected);assert.equal(JSON.stringify(source),snapshot);
assert.equal(displayQuestion(WHITE_LABEL_EVENT,expected),expected);
assert.equal(displayQuestion('Free Supplement Store Website Review',source.question),source.question);
assert.equal(displayQuestion(WHITE_LABEL_EVENT,'What’s the biggest challenge your agency is facing right now?'),'What’s the biggest challenge your agency is facing right now?');
console.log('PASS verified display label: choices inside question, no duplication, original Q/A unchanged, other forms and Q5 unchanged');
