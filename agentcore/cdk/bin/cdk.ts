#!/usr/bin/env node
import { App } from "aws-cdk-lib";
import {
  readAgentCoreProject,
  resolveTargetStacks,
  transformAgentCoreJson,
} from "@aws/agentcore-cdk";
import { AgentCoreStack } from "../lib/cdk-stack";

const project = readAgentCoreProject();
const app = new App();
for (const stack of resolveTargetStacks({
  projectName: project.projectName,
  targets: project.targets,
  deployedState: project.deployedState,
})) {
  new AgentCoreStack(app, stack.stackName, {
    env: stack.env,
    tags: stack.tags,
    description: stack.description,
    application: transformAgentCoreJson(project.agentCoreJson, {
      projectRoot: project.projectRoot,
      credentials: stack.credentials,
      target: stack.target,
    }),
  });
}
app.synth();
