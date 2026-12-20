import React from 'react';
import {render,screen,fireEvent,waitFor,cleanup} from '@testing-library/react';
import {afterEach,expect,test,vi} from 'vitest';
import App from './App.jsx';
afterEach(()=>{cleanup();vi.restoreAllMocks();});
const config={title:'Test Agent',headline:'Evidence first',description:'Demo',fields:[{key:'input',label:'Input',multiline:true}],sample:{input:'sample'},primary:'input',runs:[],actions:[],run_label:'Analyze',approve_label:'Approve'};
test('runs input through review and approval',async()=>{
 const run={id:'1',payload:{input:'sample'},report:'Draft report',mode:'offline demo',status:'pending_review',trace:[],evidence:{},created_at:new Date().toISOString(),duration:.1};
 let approved=false;
 vi.stubGlobal('fetch',vi.fn(async(url,options)=>({ok:true,json:async()=>{
  if(url==='/api/workspace')return {...config,runs:approved?[{...run,status:'approved'}]:[]};
  if(url==='/api/runs')return run;
  if(url.includes('/approve')){expect(JSON.parse(options.body).report).toBe('Edited draft');approved=true;return {status:'approved'};}
 }})));
 render(<App/>);await screen.findByText('Evidence first');
 fireEvent.click(screen.getByRole('button',{name:'Analyze →'}));
 await screen.findByDisplayValue('Draft report');
 fireEvent.change(screen.getByLabelText('Review and edit'),{target:{value:'Edited draft'}});
 fireEvent.click(screen.getByRole('button',{name:'Approve'}));
 await waitFor(()=>expect(screen.getByLabelText('Review and edit')).toHaveAttribute('readonly'));
});
test('shows backend errors and allows retry',async()=>{
 vi.stubGlobal('fetch',vi.fn(async(url)=>({ok:url.includes('workspace'),json:async()=>url.includes('workspace')?config:{detail:'Invalid input'}})));
 render(<App/>);await screen.findByText('Evidence first');
 fireEvent.click(screen.getByRole('button',{name:'Analyze →'}));
 expect(await screen.findByRole('alert')).toHaveTextContent('Invalid input');
 expect(screen.getByRole('button',{name:'Analyze →'})).toBeEnabled();
});
