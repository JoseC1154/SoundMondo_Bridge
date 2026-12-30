// FILE: experiments/df_host/host.cpp
#include "diagnostic.hpp"
#include <pin.hpp> // Generated in the temporary build only.
#include <cstdio>
#include <dlfcn.h>
#include <fcntl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>
#include <memory>
#include <vector>
#ifdef DF_RESTRICTED
#include <cstddef>
#include <linux/audit.h>
#include <linux/filter.h>
#include <linux/seccomp.h>
#include <sys/prctl.h>
#include <sys/syscall.h>
#endif

namespace df {
void require(bool ok) { if (!ok) throw "diagnostic failed"; }
void ok(tresult r) { require(r==kResultOk); }
#ifdef DF_RESTRICTED
// Test-only process restriction after dlopen. No opens, sockets, device
// controls or new threads from ModuleEntry through process exit.
void restrictLifecycle() {
#define PERMIT(call) BPF_JUMP(BPF_JMP|BPF_JEQ|BPF_K, SYS_##call, 0, 1), BPF_STMT(BPF_RET|BPF_K, SECCOMP_RET_ALLOW)
    sock_filter rules[]={
        BPF_STMT(BPF_LD|BPF_W|BPF_ABS,offsetof(seccomp_data,arch)),
        BPF_JUMP(BPF_JMP|BPF_JEQ|BPF_K,AUDIT_ARCH_X86_64,1,0),
        BPF_STMT(BPF_RET|BPF_K,SECCOMP_RET_KILL_PROCESS),
        BPF_STMT(BPF_LD|BPF_W|BPF_ABS,offsetof(seccomp_data,nr)),
        PERMIT(write), PERMIT(exit_group), PERMIT(exit), PERMIT(brk),
        PERMIT(mmap), PERMIT(munmap), PERMIT(mprotect), PERMIT(futex),
        PERMIT(newfstatat), PERMIT(fstat), PERMIT(close), PERMIT(rt_sigreturn),
        BPF_STMT(BPF_RET|BPF_K,SECCOMP_RET_KILL_PROCESS)
    };
#undef PERMIT
    sock_fprog policy{static_cast<unsigned short>(sizeof rules/sizeof *rules),rules};
    require(!prctl(PR_SET_NO_NEW_PRIVS,1,0,0,0));
    require(!prctl(PR_SET_SECCOMP,SECCOMP_MODE_FILTER,&policy));
}
#endif
struct FD {
    int n;
    ~FD() { if (n>=0) close(n); }
};

// Snapshot, compare to the exact local build and seal before loading.
void* openDiagnostic(const char* path) {
    require(!std::strcmp(path,pinnedPath));
    FD source{open(path,O_RDONLY|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK)};
    struct stat st{};
    require(source.n>=0 && !fstat(source.n,&st) && S_ISREG(st.st_mode)
            && st.st_size==sizeof pinnedBytes && st.st_nlink==1);
    std::vector<unsigned char> bytes(sizeof pinnedBytes);
    require(read(source.n,bytes.data(),bytes.size())==st.st_size &&
            !std::memcmp(bytes.data(),pinnedBytes,bytes.size()));
    FD sealed{memfd_create("DF-sine",MFD_CLOEXEC|MFD_ALLOW_SEALING)};
    require(sealed.n>=0 && write(sealed.n,bytes.data(),bytes.size())==st.st_size);
    require(!fcntl(sealed.n,F_ADD_SEALS,F_SEAL_WRITE|F_SEAL_SHRINK|F_SEAL_GROW|F_SEAL_SEAL));
    char name[64];
    std::snprintf(name,sizeof name,"/proc/self/fd/%d",sealed.n);
    void* lib=dlopen(name,RTLD_NOW|RTLD_LOCAL);
    require(lib!=nullptr);
    return lib;
}

struct Host final : Object<IHostApplication,IHostApplication_iid> {
    tresult getName(String128 name) override {
        std::memcpy(name,u"DF",sizeof u"DF");
        return kResultOk;
    }
    tresult createInstance(TUID,TUID,void** out) override { *out=nullptr; return kNoInterface; }
};
struct Stream final : Object<IBStream,IBStream_iid> {
    unsigned char data[8]{};
    int32 pos=0, size=0;
    tresult read(void* b,int32 n,int32* done) override {
        if (!b || n<0 || n>size-pos) return kResultFalse;
        std::memcpy(b,data+pos,n);
        pos+=n;
        if (done) *done=n;
        return kResultOk;
    }
    tresult write(void* b,int32 n,int32* done) override {
        if (!b || n<0 || n>8-pos) return kResultFalse;
        std::memcpy(data+pos,b,n);
        pos+=n;
        if (size<pos) size=pos;
        if (done) *done=n;
        return kResultOk;
    }
    tresult seek(int64 p,int32 mode,int64* out) override {
        if (mode!=kIBSeekSet || p<0 || p>size) return kInvalidArgument;
        pos=p;
        if (out) *out=pos;
        return kResultOk;
    }
    tresult tell(int64* out) override { *out=pos; return kResultOk; }
    IBStream* rewind() { ok(seek(0,kIBSeekSet,nullptr)); return this; }
    bool matches(const Stream& other) const {
        return size==8 && other.size==8 && !std::memcmp(data,other.data,8);
    }
};
struct Notes final : Object<IEventList,IEventList_iid> {
    Event e{};
    int32 getEventCount() override { return 1; }
    tresult getEvent(int32 i,Event& v) override {
        if (i) return kInvalidArgument;
        v=e; return kResultOk;
    }
    tresult addEvent(Event&) override { return kNotImplemented; }
};
struct Point final : Object<IParamValueQueue,IParamValueQueue_iid> {
    ParamID getParameterId() override { return level; }
    int32 getPointCount() override { return 1; }
    tresult getPoint(int32 i,int32& offset,double& value) override {
        if (i) return kInvalidArgument;
        offset=0; value=.25;
        return kResultOk;
    }
    tresult addPoint(int32,double,int32&) override { return kNotImplemented; }
};
struct Changes final : Object<IParameterChanges,IParameterChanges_iid> {
    Point point;
    int32 getParameterCount() override { return 1; }
    IParamValueQueue* getParameterData(int32 i) override { return i?nullptr:&point; }
    IParamValueQueue* addParameterData(const ParamID&,int32&) override { return nullptr; }
};

struct Release { void operator()(FUnknown* p) const { p->release(); } };
template<class I> using Ref=std::unique_ptr<I,Release>;
template<class I> Ref<I> create(IPluginFactory* factory,const TUID cid,const TUID iid) {
    void* p=nullptr;
    ok(factory->createInstance(cid,iid,&p));
    require(p);
    return Ref<I>(static_cast<I*>(p));
}
struct Lifecycle {
    IComponent* c;
    IAudioProcessor* p;
    IEditController* ctl;
    bool comp=false, controller=false, audio=false, events=false, active=false, running=false;
    bool close() {
        bool good=true;
        if (running) good&=p->setProcessing(false)==kResultOk;
        if (active) good&=c->setActive(false)==kResultOk;
        if (events) good&=c->activateBus(kEvent,kInput,0,false)==kResultOk;
        if (audio) good&=c->activateBus(kAudio,kOutput,0,false)==kResultOk;
        if (controller) good&=ctl->terminate()==kResultOk;
        if (comp) good&=c->terminate()==kResultOk;
        running=active=audio=events=controller=comp=false;
        return good;
    }
    ~Lifecycle() { close(); }
    void render(bool change,std::vector<float>& output) {
        Notes on,off;
        on.e.type=Event::kNoteOnEvent;
        on.e.noteOn.pitch=69; on.e.noteOn.velocity=1; on.e.noteOn.noteId=1;
        off.e.type=Event::kNoteOffEvent;
        off.e.noteOff.pitch=69; off.e.noteOff.noteId=1;
        Changes changes;
        ok(c->setActive(true)); active=true;
        ok(p->setProcessing(true)); running=true;
        for (int i=0;i<frames;i+=block) {
            float left[block]{},right[block]{};
            float* planes[]={left,right};
            AudioBusBuffers bus{};
            bus.numChannels=2;
            bus.channelBuffers32=planes;
            ProcessData d{};
            d.processMode=kOffline;
            d.symbolicSampleSize=kSample32;
            d.numSamples=block;
            d.numOutputs=1;
            d.outputs=&bus;
            if (i==rate/4) d.inputEvents=&on;
            if (i==3*rate/4) d.inputEvents=&off;
            if (!i && change) d.inputParameterChanges=&changes;
            ok(p->process(d));
            for (int j=0;j<block;j++) {
                require(std::isfinite(left[j]) && left[j]==right[j] && std::abs(left[j])<1);
                output.push_back(left[j]); output.push_back(right[j]);
            }
        }
        ok(p->setProcessing(false)); running=false;
        ok(c->setActive(false)); active=false;
    }
};

void run(IPluginFactory* factory,std::vector<float>& out) {
    Host host;
    PClassInfo ci{},ei{};
    require(factory && factory->countClasses()==2);
    ok(factory->getClassInfo(0,&ci)); ok(factory->getClassInfo(1,&ei));
    require(same(ci.cid,sine) && same(ei.cid,control) &&
            !std::strcmp(ci.category,kVstAudioEffectClass) &&
            !std::strcmp(ei.category,kVstComponentControllerClass));
    auto c=create<IComponent>(factory,sine,IComponent_iid);
    auto ctl=create<IEditController>(factory,control,IEditController_iid);
    void* raw=nullptr;
    ok(c->queryInterface(IAudioProcessor_iid,&raw));
    Ref<IAudioProcessor> p(static_cast<IAudioProcessor*>(raw));
    require(raw);
    Lifecycle session{c.get(),p.get(),ctl.get()};
    ok(c->setIoMode(kOfflineProcessing));
    ok(c->initialize(&host)); session.comp=true;
    TUID id{};
    ok(c->getControllerClassId(id)); require(same(id,control));
    ok(ctl->initialize(&host)); session.controller=true;
    ParameterInfo info{};
    require(ctl->getParameterCount()==1);
    ok(ctl->getParameterInfo(0,info)); require(info.id==level);
    Stream baseline,ui,empty;
    require(c->setState(&empty)==kInvalidArgument && ctl->setState(&empty)==kInvalidArgument);
    require(ctl->setParamNormalized(level,1.1)==kInvalidArgument);
    ok(c->getState(&baseline));
    ok(ctl->setComponentState(baseline.rewind()));
    ok(ctl->getState(&ui));
    require(ctl->getParamNormalized(level)==.5);
    require(!c->getBusCount(kAudio,kInput) && c->getBusCount(kAudio,kOutput)==1 &&
            c->getBusCount(kEvent,kInput)==1);
    SpeakerArrangement stereo=SpeakerArr::kStereo;
    ok(p->setBusArrangements(nullptr,0,&stereo,1));
    ok(p->canProcessSampleSize(kSample32));
    ProcessSetup setup{kOffline,kSample32,block,rate};
    ok(p->setupProcessing(setup));
    ok(c->activateBus(kAudio,kOutput,0,true)); session.audio=true;
    ok(c->activateBus(kEvent,kInput,0,true)); session.events=true;
    session.render(false,out);
    ok(ctl->setParamNormalized(level,.25));
    session.render(true,out);
    Stream changed;
    ok(c->getState(&changed));
    require(!changed.matches(baseline));
    ok(ctl->setComponentState(changed.rewind()));
    require(ctl->getParamNormalized(level)==.25);
    ok(c->setState(baseline.rewind()));
    ok(ctl->setComponentState(baseline.rewind()));
    ok(ctl->setState(ui.rewind()));
    session.render(false,out);
    Stream check,uiCheck;
    ok(c->getState(&check)); ok(ctl->getState(&uiCheck));
    require(check.matches(baseline) && uiCheck.matches(ui) && ctl->getParamNormalized(level)==.5);
    require(session.close());
}
}
int main(int argc,char** argv) {
    using namespace df;
    void* lib=nullptr;
    bool entered=false;
    bool (*leave)()=nullptr;
    try {
        require(argc==3 && !std::strcmp(argv[2],"df-sine-v1"));
        std::vector<float> data;
        data.reserve(6*frames);
        lib=openDiagnostic(argv[1]);
        auto enter=reinterpret_cast<bool(*)(void*)>(dlsym(lib,"ModuleEntry"));
        auto factory=reinterpret_cast<IPluginFactory*(*)()>(dlsym(lib,"GetPluginFactory"));
        leave=reinterpret_cast<bool(*)()>(dlsym(lib,"ModuleExit"));
#ifdef DF_RESTRICTED
        restrictLifecycle();
#endif
        require(enter && leave && factory && enter(lib));
        entered=true;
        {
            Ref<IPluginFactory> f(factory());
            run(f.get(),data);
        }
        entered=false;
        require(leave() && live==0);
        int result=dlclose(lib);
        lib=nullptr;
        require(!result && data.size()==6*frames);
        require(std::fwrite(data.data(),sizeof(float),data.size(),stdout)==data.size());
        return std::fflush(stdout)?1:0;
    } catch (...) {
        if (entered) leave();
        if (lib) dlclose(lib);
        std::fprintf(stderr,"DF rejected\n");
        return 1;
    }
}
