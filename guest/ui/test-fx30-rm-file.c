/* SPDX-License-Identifier: MIT */
/* Focused host test: cc -std=c11 -Wall -Wextra -Werror -pthread
 * -fsanitize=address,undefined -fno-omit-frame-pointer -no-pie
 * guest/ui/test-fx30-rm-file.c -o /tmp/fx30-rm-test
 * Run each case in an empty temporary directory. Including the provider lets
 * teardown join its worker without adding a guest lifecycle API for tests. */
#include "rm-file-device.c"
#include <assert.h>
#include <stddef.h>
#include <sys/wait.h>

struct test_buffer { unsigned int bytes,owner,source;unsigned char data[136]; };
static void (*test_callback)(void *,unsigned long);
static unsigned int registered,registrations,unregistrations,completed,allocated,released;
static unsigned int sent_count,alloc_fail,send_fail,reg_fail,stat_fail,unreg_fail,wrong_owner;
static struct {unsigned int destination,source,bytes;unsigned char data[136];} sent[32];
static struct test_buffer *buffer(void *p){return (void *)((char *)p - offsetof(struct test_buffer,data));}
static unsigned int test_size(void *p){return buffer(p)->bytes;}
static void test_source(void *p,unsigned int source){buffer(p)->source=source;}
static int test_allocate(unsigned int owner,void **out,unsigned int n,unsigned int count){
    assert(owner && count==1 && n<=136);
    if(alloc_fail){*out=0;return -1021;}
    struct test_buffer *b=calloc(1,sizeof *b);assert(b);
    b->bytes=n;b->owner=owner;*out=b->data;allocated++;return 0;
}
static int test_release(unsigned int owner,void *p){
    assert(p && buffer(p)->owner==owner);free(buffer(p));released++;return 0;
}
static void record(const char *tag,const char *text){
    assert(tag && text);
    if(!strcmp(tag,"FULL_RM_FILE_REQUEST_FREE ") ||
       (!strcmp(tag,"FULL_RM_FILE_FAULT ") && strstr(text,"opcode=")))
        __atomic_fetch_add(&completed,1,__ATOMIC_RELEASE);
}
static int test_send(unsigned int dst,void *p){
    if(send_fail)return -1021;
    assert(sent_count<32 && buffer(p)->owner==dst);
    unsigned int i=sent_count++;
    sent[i].destination=dst;sent[i].source=buffer(p)->source;sent[i].bytes=test_size(p);
    memcpy(sent[i].data,p,test_size(p));
    int rc=0;
    if(wrong_owner)assert(native_rm_file_release(dst^0x10,p,test_release,0,&rc)==1 && rc==-1021);
    assert(native_rm_file_release(dst,p,test_release,record,&rc)==1 && !rc);
    return 0;
}
static int test_reg(unsigned int id,void **handle,void *cb,unsigned long arg){
    assert(id==NATIVE_RM_FILE_SID && !arg);registrations++;
    if(reg_fail)return -1021;
    test_callback=cb;*handle=(void *)0x1234;registered=1;return 0;
}
static int test_unreg(unsigned int id,void *handle){
    assert(id==NATIVE_RM_FILE_SID && handle==(void *)0x1234);unregistrations++;
    if(unreg_fail)return -1021;
    registered=0;return 0;
}
static int test_stat(unsigned int id,void *p){
    assert(id==NATIVE_RM_FILE_SID);memset(p,0,16);
    ((unsigned int *)p)[1]=registered?(stat_fail?2:1):0;return 0;
}
static void *make_request(unsigned int opcode,unsigned int payload){
    void *p=0;assert(!test_allocate(NATIVE_RM_FILE_SID,&p,24+payload,1));
    put32(p,opcode);put16((unsigned char *)p+4,1);put16((unsigned char *)p+6,payload);
    put32((unsigned char *)p+8,0x1d5e111);
    for(unsigned int i=16;i<24;i++)((unsigned char *)p)[i]=(unsigned char)i;
    return p;
}
static unsigned int invoke(void *p){
    unsigned int before=sent_count,next=__atomic_load_n(&completed,__ATOMIC_ACQUIRE)+1;
    test_callback(p,0);
    for(unsigned int i=0;i<3000 && __atomic_load_n(&completed,__ATOMIC_ACQUIRE)<next;i++)usleep(1000);
    assert(__atomic_load_n(&completed,__ATOMIC_ACQUIRE)==next);return before;
}
static void check_reply(unsigned int i,unsigned int code,unsigned int bytes){
    assert(i<sent_count && sent[i].bytes==24+bytes && u32(sent[i].data+12)==code);
    assert(sent[i].destination==0x1d5e111 && sent[i].source==NATIVE_RM_FILE_SID);
    assert(u16(sent[i].data+6)==bytes);
    for(unsigned int j=16;j<24;j++)assert(sent[i].data[j]==j);
}
static void teardown(void){
    if(registered){unreg_fail=0;assert(!test_unreg(NATIVE_RM_FILE_SID,state.receiver));}
    stop_worker();if(state.fd>=0){close(state.fd);state.fd=-1;}
    for(unsigned int i=0;i<16;i++)assert(!leases[i].p);
    assert(!queue_count && allocated==released);
}
int main(int argc,char **argv){
    assert(argc==4);const char *mode=argv[1];
    assert(!unsetenv("MENU_RM_FILE_IMAGE") && !unsetenv("MENU_RM_FILE_CLAIM"));
    assert(!unsetenv("MENU_RM_FILE_PRESENT"));
    if(strcmp(argv[2],"unset"))assert(!setenv("MENU_RM_FILE_PRESENT",argv[2],1));
    assert(!setenv("MENU_RM_FILE_SLOT",argv[3],1));
    unsigned int slot=(unsigned int)atoi(argv[3]),present=strcmp(argv[2],"0")!=0;
    unsigned char boot[512]={0};boot[510]=0x55;boot[511]=0xaa;
    put16(boot+11,512);boot[13]=32;put16(boot+19,8192);
    int fd=open("card",O_CREAT|O_EXCL|O_RDWR,0600);assert(fd>=0);
    assert(!ftruncate(fd,MIN_IMAGE_BYTES) && pwrite(fd,boot,sizeof boot,0)==sizeof boot);close(fd);
    if(!strcmp(mode,"badbacking")){fd=open("card",O_WRONLY);assert(fd>=0 && !ftruncate(fd,16));close(fd);}
    if(!strcmp(mode,"symlink")){assert(!rename("card","real") && !symlink("real","card"));}
    if(!strcmp(mode,"claim")){fd=open("claim",O_CREAT|O_EXCL|O_WRONLY,0600);assert(fd>=0);close(fd);}
    reg_fail=!strcmp(mode,"regfail");stat_fail=!strcmp(mode,"rollback") || !strcmp(mode,"retained");
    unreg_fail=!strcmp(mode,"retained");wrong_owner=!strcmp(mode,"wrongfree");
    struct full_imaging_io io={test_allocate,test_release,test_source,test_send,test_size,0,record};
    int rc=native_rm_file_start("card","claim",&io,test_reg,test_unreg,test_stat);
    if(!strcmp(mode,"invalid")){
        assert(rc && !registered && !registrations && access("claim",F_OK));
        assert(native_rm_file_start("card","claim",&io,test_reg,test_unreg,test_stat)==-1);return 0;
    }
    if(!strcmp(mode,"badbacking") || !strcmp(mode,"symlink") || !strcmp(mode,"claim") || reg_fail){
        assert(rc && !registered && !worker_live && state.fd==-1 && !access("claim",F_OK));return 0;
    }
    if(stat_fail){
        assert(rc && unregistrations==1);
        if(!unreg_fail){assert(!registered && !worker_live && state.fd==-1);return 0;}
        assert(registered && worker_live && state.fd>=0 && state.faults);
        unsigned int i=invoke(make_request(9,112));check_reply(i,SYSTEM_ERROR,0);teardown();return 0;
    }
    assert(!rc && registered && registrations==1 && test_callback && state.present==present);
    assert(!native_rm_file_start("other","other-claim",&io,test_reg,test_unreg,test_stat));
    assert(registrations==1 && access("other-claim",F_OK));
    if(!strcmp(mode,"fork")){
        pid_t child=fork();assert(child>=0);
        if(!child){alarm(2);assert(native_rm_file_start(0,0,0,0,0,0)==-1);_exit(0);}
        int status=0;assert(waitpid(child,&status,0)==child && WIFEXITED(status) && !WEXITSTATUS(status));
    }
    unsigned int i=invoke(make_request(9,112));check_reply(i,0,112);
    if(wrong_owner){
        assert(state.faults);i=invoke(make_request(9,112));check_reply(i,SYSTEM_ERROR,0);teardown();return 0;
    }
    unsigned char topology[112]={0};put32(topology,1);
    for(unsigned int j=0;j<3;j++)put32(topology+4+j*36,j);
    put32(topology+8+slot*36,1);put32(topology+12+slot*36,2);put32(topology+20+slot*36,0x20);
    assert(!memcmp(sent[i].data+24,topology,sizeof topology));
    for(unsigned int j=0;j<3;j++){
        void *p=make_request(2,8);put32((unsigned char *)p+24,0x101+j);
        i=invoke(p);check_reply(i,0,8);
        assert(u32(sent[i].data+24)==0x101+j && u32(sent[i].data+28)==(present?3:0));
    }
    void *p=make_request(3,4);put32((unsigned char *)p+24,0x80af016f);
    if(!strcmp(mode,"allocfail"))alloc_fail=1;
    if(!strcmp(mode,"sendfail"))send_fail=1;
    i=invoke(p);
    if(alloc_fail || send_fail){assert(sent_count==i && !state.notifications && state.faults);teardown();return 0;}
    check_reply(i,0,4);assert(sent_count==i+2);
    assert(sent[i+1].destination==0x80af016f && sent[i+1].source==0x80af016f && sent[i+1].bytes==7);
    unsigned char initial[7]={2,0,0,0,0,0,0};initial[3]=1U<<slot;initial[4+slot]=present?2:0;
    assert(!memcmp(sent[i+1].data,initial,7) && state.notifications==1);
    /* Later env changes cannot silently turn the retained backing into a card. */
    assert(!setenv("MENU_RM_FILE_PRESENT",present?"0":"1",1));
    p=make_request(2,8);put32((unsigned char *)p+24,0x101+slot);
    i=invoke(p);check_reply(i,0,8);assert(u32(sent[i].data+28)==(present?3:0));
    /* Native media commands 10/11/14 and unknown requests must not ACK data work. */
    const unsigned int commands[]={10,11,14,99};
    for(unsigned int j=0;j<sizeof commands/sizeof *commands;j++){
        i=invoke(make_request(commands[j],4));check_reply(i,present?UNSUPPORTED:NO_MEDIA,0);
    }
    p=make_request(9,112);put16((unsigned char *)p+4,2);
    i=invoke(p);check_reply(i,BAD_ARG,0);
    p=make_request(3,4);put32((unsigned char *)p+24,0);
    i=invoke(p);check_reply(i,0,4);assert(sent_count==i+1 && !state.subscriber);
    fd=open("card",O_RDONLY);assert(fd>=0);
    unsigned char data[4096];
    for(unsigned int offset=0;offset<MIN_IMAGE_BYTES;offset+=sizeof data){
        assert(pread(fd,data,sizeof data,offset)==sizeof data);
        for(unsigned int j=0;j<sizeof data;j++)assert(data[j]==(offset+j<sizeof boot?boot[offset+j]:0));
    }
    close(fd);
    fd=open("card",O_WRONLY);assert(fd>=0 && !ftruncate(fd,16));close(fd);
    p=make_request(2,8);put32((unsigned char *)p+24,0x101+slot);
    i=invoke(p);check_reply(i,NO_MEDIA,0);
    i=invoke(make_request(9,112));check_reply(i,NO_MEDIA,0);
    p=make_request(3,4);put32((unsigned char *)p+24,0x80af016f);
    i=invoke(p);check_reply(i,NO_MEDIA,0);assert(sent_count==i+1);
    teardown();return 0;
}
