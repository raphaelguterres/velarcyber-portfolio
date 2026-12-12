import { buildDailyPlan } from './daily-plan.mjs';

// The scheduled reminder uses the same plan as the private office.
const plan = await buildDailyPlan();
console.log(JSON.stringify(plan, null, 2));
if (plan.status === 'unavailable') process.exitCode = 1;
